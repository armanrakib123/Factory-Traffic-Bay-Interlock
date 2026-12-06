# Factory Floor Traffic & Bay Interlock System

Industrial IoT event-driven backend, safety-critical traffic state machine, PLC controller simulator, and real-time Operator.

## Technology Stack

- **Backend**: Python 3.12, Django 5.1, Django REST Framework, `drf-spectacular` (OpenAPI / Swagger)
- **Domain Engine**: Pure Python (zero Django/HTTP dependencies)
- **Database**: PostgreSQL (via Docker Compose / env configuration) with SQLite fallback for zero-config local execution
- **Async / Non-Blocking Timers**: `NonBlockingTransitionScheduler` (`threading.Timer` + DB-persisted transition deadlines), with optional Celery + Redis worker integration
- **Frontend**: Next.js 15 (App Router), React 19, Tailwind CSS, Lucide Icons
- **Testing & Packaging**: Pytest + `pytest-django`, Docker & Docker Compose, Postman Collection

---

## 1. Architecture & Concurrency Strategy

### Four-Layer Architectural Separation

1. **Transport Layer (`backend/apps/*/views.py`, `serializers.py`, `config/urls.py`)**
   - Handles HTTP request parsing, strict payload validation, and structured HTTP status mapping (`201`, `202`, `200`, `400`, `404`, `409`).
   - Contains **zero scheduling or state-machine logic**.
   - Explicitly rejects raw signal state writes (`SafetyValidator.reject_raw_state_write`).

2. **Domain Engine (`backend/apps/traffic_engine/domain/`)**
   - Pure Python module (`enums.py`, `exceptions.py`, `models.py`, `safety_validator.py`, `scoring.py`, `scheduler.py`, `state_machine.py`) with **no Django or HTTP imports**.
   - Independently unit-testable without a database, HTTP server, or browser.
   - Multi-junction ready by design: no junction ID (including `junction-a`) is hardcoded in the domain engine or UI.

3. **Persistence Layer (`backend/apps/junctions/`, `telemetry/`, `audit/`, `controllers/`)**
   - Persists junction definitions, desired vs. actual signal states, active/target transition phases, transition deadlines, queued vehicles, per-vehicle sequence trackers, idempotent `ProcessedEvent` records (`event_id` primary key UNIQUE constraint), `ControllerCommand` history, and append-only `AuditLog` rows.

4. **Controller Adapter (`backend/apps/controllers/adapters.py`)**
   - `PlcControllerAdapter` abstraction with `SimulatedPlcController`.
   - Emitting a command sets `desired_signals` and creates a `PENDING` `ControllerCommand`. `actual_signals` is updated **only** upon receiving a valid `ACK` matching the current `pending_command_id`.

### Concurrency & Race-Condition Prevention

Events arriving milliseconds apart (e.g., Truck arrival + Emergency preemption + Manual override + Clearance) are serialized using a **two-layer concurrency strategy**:

1. **Per-Junction In-Process Lock (`JunctionLockManager`)**: Uses a thread-safe registry of `threading.RLock` keyed by `junction_id`. Mutations on Junction A never block Junction B, while concurrent HTTP threads and background timer callbacks targeting the same junction execute strictly one at a time.
2. **Database Transaction & Row Locking (`transaction.atomic()` + `select_for_update()`)**: Inside the lock, `PersistenceMapper.load_locked()` acquires a database row lock on the `Junction` and `JunctionState` rows (`SELECT ... FOR UPDATE` in PostgreSQL) and increments a monotonic `version` field on every commit.
3. **Side-Effect Ordering**: Non-blocking timers (`transition_scheduler`) are scheduled **after** the DB transaction commits so worker threads always observe committed state.
4. **Idempotency & Out-of-Order Protection**:
   - `ProcessedEvent.event_id` has a database primary-key `UNIQUE` constraint; duplicate events return `200 DUPLICATE_IGNORED` without mutating queues.
   - `VehicleSequenceTracker` records the highest `sequence_no` per `(junction, vehicle_id)`; stale/delayed out-of-order sequences (`sequence_no <= last_sequence_no`) are logged as `STALE_SEQUENCE_IGNORED` without corrupting state.
   - `VEHICLE_CLEARED` on an empty queue raises `QueueUnderflowError` (`409 Conflict`), guaranteeing queues never drop below `0`.

---

## 2. Scheduling & State Machine

### Deterministic Phase Scoring Formula

Directions are grouped into two non-conflicting phase axes:
- `NORTH_SOUTH` (`NORTH` + `SOUTH`)
- `EAST_WEST` (`EAST` + `WEST`)

Vehicle priorities:
- `EMERGENCY`: `4`
- `TRUCK`: `3`
- `FORKLIFT`: `2`
- `EMPLOYEE_VEHICLE`: `1`

For each direction $d$ with queued vehicles $Q_d$:

$$\text{Score}(d) = (Q_d \times 10) + (P_d \times 20) + (W_d \times 0.5) + S_d$$

where:
- $Q_d$ = number of waiting vehicles on direction $d$
- $P_d$ = highest vehicle priority currently waiting on direction $d$ ($0$ if empty)
- $W_d$ = wait time in seconds of the oldest waiting vehicle on direction $d$
- $S_d$ = starvation protection bonus: **$+50$** if $W_d \ge 60\text{s}$, else **$0$**

Phase score is the sum of its two direction scores: $\text{PhaseScore}(G) = \sum_{d \in G} \text{Score}(d)$.
- **Tie-breaker**: If both non-empty axes tie, the currently `active_phase` is retained to avoid unnecessary clearance churn; otherwise `NORTH_SOUTH` takes precedence.
- **Emergency Override**: Any active `EMERGENCY` vehicle bypasses normal scoring and preempts immediately using deterministic FIFO (`arrived_at`, `sequence_no`) across emergencies.

### Hard Safety Invariants & Transition Rules

1. **No Conflicting Greens**: `SafetyValidator` rejects any signal map where both `NORTH/SOUTH` and `EAST/WEST` are non-`RED` simultaneously.
2. **Mandatory Clearance Sequence**: Switching active green axis **always** traverses:
   `GREEN (Axis A)` $\rightarrow$ `YELLOW (5s, Axis A)` $\rightarrow$ `ALL_RED (2s)` $\rightarrow$ `GREEN (Axis B)`
   Direct `GREEN -> GREEN` or `YELLOW -> GREEN` transitions raise `InvalidTransitionError`.
3. **No Direct State Writes**: Clients may only submit intents (`MANUAL_GREEN_REQUEST`, `RETURN_TO_AUTOMATIC`, `RESET_FAIL_SAFE`). Any payload containing raw signal keys (`north`, `south`, `east`, `west`, `signals`) returns `400 DIRECT_STATE_WRITE_FORBIDDEN`.
4. **Desired vs. Actual State Divergence**: Controller `NACK`, `OFFLINE`, or ACK timeout immediately forces `mode = DEGRADED` and `desired_signals = ALL_RED` without updating `actual_signals` to `GREEN`.
5. **Non-Blocking Timers**: HTTP handlers never call `sleep()`. All `5s` YELLOW and `2s` ALL_RED transitions and delayed ACKs run on `NonBlockingTransitionScheduler` background timers.

### Emergency Preemption & Manual Override Arbitration

- **Emergency during Automatic or Manual**: Immediately preempts `AUTOMATIC` or `MANUAL` mode, cancels manual override, preserves mandatory `YELLOW (5s) -> ALL_RED (2s)` clearance if switching axes, and grants `GREEN` to the emergency axis.
- **Manual during Emergency / Degraded**: Rejected with `409 COMMAND_REJECTED`.
- **Conflicting Manual Commands**: First valid `MANUAL_GREEN_REQUEST` locks that axis; conflicting requests for the opposite axis are rejected (`409`) until `RETURN_TO_AUTOMATIC` or expiration.
- **Manual Override Expiration**: Manual overrides automatically expire after `300s` (5 minutes), reverting the junction to `AUTOMATIC`.

---

## 3. Crash Recovery Protocol

Every state transition, desired/actual signal map, `transition_phase`, `target_phase`, `transition_deadline`, `pending_command_id`, active queues, and audit logs are persisted inside PostgreSQL/SQLite transactions.

If the backend process crashes mid-transition (for example, during `YELLOW` or `ALL_RED`, or while awaiting a PLC `ACK`), `JunctionOrchestrator.recover_incomplete_transitions()` executes on startup:

1. Scans `JunctionState` for any junction with `transition_phase in ('YELLOW', 'ALL_RED')` or `pending_command_id IS NOT NULL`.
2. Acquires the per-junction lock and DB row lock.
3. Marks `mode = DEGRADED` and `controller_status = DEGRADED` (never blindly resuming `GREEN` without physical PLC verification).
4. Supersedes any stale `PENDING` commands and sets `desired_signals = ALL_RED`, `transition_phase = IDLE_ALL_RED`.
5. Dispatches a fresh `ALL_RED` reconciliation command (`CRASH_RECOVERY_ALL_RED_RECONCILIATION`) to the PLC adapter and writes a `CRASH_RECOVERY_DEGRADED` audit record.
6. Automatic scheduling resumes **only** after the physical/simulated PLC sends `ACK` confirming `ALL_RED` (`FAIL_SAFE_RECOVERED`).

---

## 4. Assumptions / Questions / Requirement Issues

1. **AGV Vehicle Type Mapping**: Section 1 mentions forklifts, AGVs, delivery trucks, and emergency vehicles, while Section 3A defines `vehicle_type` values as `EMERGENCY > TRUCK > FORKLIFT > EMPLOYEE_VEHICLE`. We enforced the exact Section 3A enum at the API boundary assuming AGVs report as `FORKLIFT` (same internal material-handling corridor class).
2. **Paired Axis Phases vs. Single-Direction Green**: Following industrial intersection safety, `NORTH` and `SOUTH` share the `NORTH_SOUTH` phase and `EAST` and `WEST` share the `EAST_WEST` phase. A `MANUAL_GREEN_REQUEST` for `NORTH` safely activates `NORTH+SOUTH` while holding `EAST+WEST` at `RED`.
3. **Manual Override TTL**: The assessment leaves override expiration open to policy; we chose a `300s` (5-minute) TTL (`MANUAL_OVERRIDE_TIMEOUT_SECONDS`) so forgotten overrides cannot permanently starve other bays.
4. **Multiple Simultaneous Emergencies**: When emergencies arrive on conflicting axes simultaneously, they are served strictly FIFO by arrival timestamp (`sequence_no` tie-breaker) rather than preempting an already-serving emergency mid-corridor.
5. **Single-Instance In-Memory Timers vs. Multi-Worker**: In-process `threading.Timer` + `JunctionLockManager` works cleanly out of the box on a single backend worker (`gunicorn --workers 1 --threads 8`). For multi-replica horizontal scaling, PostgreSQL `SELECT ... FOR UPDATE` protects DB consistency while `ENABLE_CELERY=true` + Redis Beat/Workers should replace in-process timers.

---

## 5. Implementation Status & Next Steps

### Completed
- Pure Python framework-agnostic `traffic_engine/domain` (SafetyValidator, TrafficStateMachine, deterministic TrafficScheduler, scoring, arbitration, exceptions).
- All required REST API endpoints (`POST /api/telemetry/events`, `GET/POST /api/junctions`, `GET /api/junctions/{id}`, `/state`, `/queues`, `POST /commands`, `POST /api/controller/ack`, `POST /simulator`, `GET /history`), plus Swagger/OpenAPI (`/api/docs/`) and Postman Collection.
- Per-junction locking + `transaction.atomic()` + `select_for_update()` concurrency protection.
- Simulated PLC adapter supporting `AUTO_ACK`, `MANUAL_HOLD`, `DELAYED_ACK`, `NACK_NEXT`, `OFFLINE`, stale-ACK rejection, and ACK timeout -> `DEGRADED`.
- Startup crash recovery protocol (`recover_incomplete_transitions`).
- Full Next.js Operator Console with live 1s polling, desired vs. actual intersection visualizer, phase scores, emergency/telemetry/manual/controller simulators, 1-click Concurrent Stress Test, dynamic Junction creation, and filterable audit table.
- Automated Pytest unit + API + concurrency + crash recovery test suite.

### Partially Implemented / Next Steps
- **Distributed Multi-Node Timers**: Celery task stub (`apps/traffic_engine/tasks.py`) is wired behind `ENABLE_CELERY=true`, but local dev defaults to in-process `threading.Timer` for zero-broker startup; a production deployment should run Celery workers + Redis or a dedicated scheduler service.
- **WebSockets / SSE & MQTT**: UI currently uses 1s polling; adding Django Channels (WebSocket) and an MQTT ingestion bridge (`paho-mqtt`) is a clean drop-in over `orchestrator.ingest_telemetry()`.
- **Authentication / RBAC**: Operator command endpoints are open for evaluation convenience; production deployment requires JWT/session auth with supervisor role checks for `MANUAL_GREEN_REQUEST` and `RESET_FAIL_SAFE`.

---

## 6. AI / Tool Usage

- **AI Coding Assistant (Antigravity / Gemini)**: Used to scaffold the Django project layout, pure Python domain state machine, DRF serializers/views, Next.js dashboard components, Pytest suites, Docker Compose setup, and documentation. All safety invariants, state transition rules, concurrency tests, and UI flows were verified locally by running `pytest`, Django migrations, live HTTP probes, and `next build`.

---

## Setup & Execution

### Option A: Local Development (Windows / macOS / Linux, Zero External Services)

#### 1. Backend (Django + PostgreSQL via `DATABASE_URL` or SQLite fallback)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1   # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
# Optional: copy .env.example to .env and set DATABASE_URL=postgresql://...
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```
- Swagger UI: `https://factory-traffic-bay-interlock.onrender.com/api/docs/`
- OpenAPI Schema: `https://factory-traffic-bay-interlock.onrender.com/api/schema/`
- Postman Collection: [`docs/Factory_Traffic_Interlock.postman_collection.json`](docs/Factory_Traffic_Interlock.postman_collection.json)

#### 2. Frontend (Next.js Operator Console)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

#### 3. Run Backend Tests
```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

### Option B: Docker Compose (PostgreSQL + Redis + Django + Next.js)
```bash
docker compose up --build
```
- Frontend Console: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/api/docs/`

---

## API Summary

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service health check |
| `POST` | `/api/telemetry/events` | Idempotent `VEHICLE_ARRIVED` / `VEHICLE_CLEARED` ingestion |
| `GET` | `/api/junctions` | List all junctions and live state |
| `POST` | `/api/junctions` | Dynamically create/configure a new junction (e.g., Junction B) |
| `GET` | `/api/junctions/{id}` | Full junction detail, signals, queues, phase scores |
| `GET` | `/api/junctions/{id}/state` | Live desired vs. actual signal state |
| `GET` | `/api/junctions/{id}/queues` | Direction-wise queues and deterministic score breakdown |
| `POST` | `/api/junctions/{id}/commands` | Submit operator intents (`MANUAL_GREEN_REQUEST`, `RETURN_TO_AUTOMATIC`, `RESET_FAIL_SAFE`) |
| `GET` | `/api/junctions/{id}/history` | Filterable immutable audit log (`?event_type=&direction=&mode=`) |
| `POST` | `/api/controller/ack` | Simulate PLC `ACK`, `NACK`, `OFFLINE`, or delayed ACK (`delay_ms`) |
| `POST` | `/api/junctions/{id}/simulator` | Configure PLC simulation mode (`AUTO_ACK`, `MANUAL_HOLD`, `DELAYED_ACK`, `NACK_NEXT`, `OFFLINE`) |
