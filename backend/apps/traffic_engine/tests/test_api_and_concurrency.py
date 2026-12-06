from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import time

import pytest
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.controllers.models import ControllerCommand
from apps.junctions.models import Junction, JunctionState, VehicleQueueItem
from apps.telemetry.models import ProcessedEvent
from apps.traffic_engine.domain import SafetyValidator, SignalState
from apps.traffic_engine.services.orchestrator import orchestrator
from apps.traffic_engine.services.timer_scheduler import transition_scheduler


@pytest.mark.django_db(transaction=True)
class TrafficApiAndConcurrencyTests(TransactionTestCase):
    def setUp(self):
        transition_scheduler.cancel_all()
        self.client = APIClient()
        self.junction = orchestrator.ensure_default_junction()

    def tearDown(self):
        transition_scheduler.cancel_all()
        # Allow any in-flight daemon timer to finish releasing DB connections before test teardown
        from apps.junctions.concurrency import junction_lock_manager

        with junction_lock_manager.acquire("junction-a"):
            pass

    def test_create_junction_b_dynamically(self):
        resp = self.client.post(
            "/api/junctions",
            {"name": "Junction B", "location": "Warehouse Bay 2", "enabled": True},
            format="json",
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] == "junction-b"
        assert data["name"] == "Junction B"
        assert data["mode"] == "AUTOMATIC"

    def test_telemetry_idempotency_and_validation(self):
        # Malformed payload rejected
        bad_resp = self.client.post("/api/telemetry/events", {"event_id": ""}, format="json")
        assert bad_resp.status_code == 400

        payload = {
            "event_id": "evt-dup-100",
            "junction_id": "junction-a",
            "vehicle_id": "truck-100",
            "vehicle_type": "TRUCK",
            "direction": "NORTH",
            "event_type": "VEHICLE_ARRIVED",
            "sequence_no": 1,
            "timestamp": "2026-12-06T10:00:00Z",
        }
        first = self.client.post("/api/telemetry/events", payload, format="json")
        assert first.status_code == 201
        assert first.json()["status"] == "PROCESSED"

        # Send identical event_id 10 more times -> deduplicated cleanly
        for _ in range(10):
            dup = self.client.post("/api/telemetry/events", payload, format="json")
            assert dup.status_code == 200
            assert dup.json()["status"] == "DUPLICATE_IGNORED"

        assert VehicleQueueItem.objects.filter(junction=self.junction).count() == 1

    def test_direct_state_write_rejected_and_manual_commands(self):
        # Raw signal write rejected
        raw = self.client.post(
            "/api/junctions/junction-a/commands",
            {"north": "GREEN", "south": "GREEN"},
            format="json",
        )
        assert raw.status_code == 400
        assert raw.json()["status"] == "DIRECT_STATE_WRITE_FORBIDDEN"

        # Valid MANUAL_GREEN_REQUEST accepted
        ok = self.client.post(
            "/api/junctions/junction-a/commands",
            {"command": "MANUAL_GREEN_REQUEST", "direction": "NORTH"},
            format="json",
        )
        assert ok.status_code == 202
        assert ok.json()["mode"] == "MANUAL"

        # Conflicting manual request rejected
        conflict = self.client.post(
            "/api/junctions/junction-a/commands",
            {"command": "MANUAL_GREEN_REQUEST", "direction": "EAST"},
            format="json",
        )
        assert conflict.status_code == 409

        # Return to AUTOMATIC accepted
        ret = self.client.post(
            "/api/junctions/junction-a/commands",
            {"command": "RETURN_TO_AUTOMATIC"},
            format="json",
        )
        assert ret.status_code == 202
        assert ret.json()["mode"] == "AUTOMATIC"

    def test_controller_ack_nack_and_immutable_audit(self):
        # Put PLC into MANUAL_HOLD so command stays PENDING for explicit ACK/NACK
        sim = self.client.post(
            "/api/junctions/junction-a/simulator",
            {"plc_simulation_mode": "MANUAL_HOLD"},
            format="json",
        )
        assert sim.status_code == 200

        # Truck arrives -> desired GREEN, actual still RED (PENDING)
        self.client.post(
            "/api/telemetry/events",
            {
                "event_id": "evt-plc-1",
                "junction_id": "junction-a",
                "vehicle_id": "truck-plc",
                "vehicle_type": "TRUCK",
                "direction": "NORTH",
                "event_type": "VEHICLE_ARRIVED",
                "sequence_no": 1,
                "timestamp": "2026-12-06T10:00:00Z",
            },
            format="json",
        )
        state = self.client.get("/api/junctions/junction-a/state").json()
        assert state["desired_signals"]["NORTH"] == "GREEN"
        assert state["actual_signals"]["NORTH"] == "RED"
        assert state["signals_diverged"] is True
        cmd_id = state["pending_command_id"]
        assert cmd_id is not None

        # Controller sends NACK -> enters DEGRADED, actual stays RED
        nack = self.client.post(
            "/api/controller/ack",
            {
                "command_id": cmd_id,
                "junction_id": "junction-a",
                "status": "NACK",
                "reason": "PLC interlock fault",
            },
            format="json",
        )
        assert nack.status_code == 200
        assert nack.json()["mode"] == "DEGRADED"
        assert nack.json()["actual_signals"]["NORTH"] == "RED"

        # Reset fail-safe + ACK ALL_RED recovers to AUTOMATIC
        reset = self.client.post(
            "/api/junctions/junction-a/commands",
            {"command": "RESET_FAIL_SAFE"},
            format="json",
        )
        assert reset.status_code == 202
        rec_cmd = reset.json()["command_id"]
        ack = self.client.post(
            "/api/controller/ack",
            {"command_id": rec_cmd, "junction_id": "junction-a", "status": "ACK"},
            format="json",
        )
        assert ack.status_code == 200
        assert ack.json()["mode"] == "AUTOMATIC"

        # Audit log is filterable & immutable
        hist = self.client.get("/api/junctions/junction-a/history?event_type=CONTROLLER_NACK").json()
        assert hist["count"] >= 1
        log_entry = AuditLog.objects.filter(junction=self.junction).first()
        with pytest.raises(PermissionError):
            log_entry.delete()

    def test_crash_recovery_protocol_marks_mid_transition_degraded(self):
        state_model = JunctionState.objects.get(junction=self.junction)
        state_model.mode = "AUTOMATIC"
        state_model.transition_phase = "YELLOW"
        state_model.active_phase = "NORTH_SOUTH"
        state_model.target_phase = "EAST_WEST"
        state_model.desired_signals = {"NORTH": "YELLOW", "SOUTH": "YELLOW", "EAST": "RED", "WEST": "RED"}
        state_model.pending_command_id = "cmd-crashed-1"
        state_model.save()
        ControllerCommand.objects.create(
            command_id="cmd-crashed-1",
            junction=self.junction,
            desired_signals=state_model.desired_signals,
            reason="YELLOW_CLEARANCE",
            status="PENDING",
        )

        recovered = orchestrator.recover_incomplete_transitions()
        assert "junction-a" in recovered

        state_model.refresh_from_db()
        assert state_model.mode == "DEGRADED"
        assert state_model.controller_status == "DEGRADED"
        assert state_model.transition_phase == "IDLE_ALL_RED"
        assert state_model.desired_signals == {"NORTH": "RED", "SOUTH": "RED", "EAST": "RED", "WEST": "RED"}
        assert state_model.pending_command_id != "cmd-crashed-1"
        assert AuditLog.objects.filter(
            junction=self.junction, event_type="CRASH_RECOVERY_DEGRADED"
        ).exists()

    def test_concurrent_events_never_corrupt_state_or_create_conflicting_greens(self):
        # Switch PLC to MANUAL_HOLD to avoid background timers racing SQLite after test teardown
        orchestrator.update_simulator_config("junction-a", "MANUAL_HOLD", enable_timers=False)

        now = datetime.now(timezone.utc)
        tasks = []
        for i in range(25):
            direction = ["NORTH", "SOUTH", "EAST", "WEST"][i % 4]
            vtype = "EMERGENCY" if i == 10 else ("TRUCK" if i % 2 == 0 else "FORKLIFT")
            tasks.append((f"evt-conc-{i}", f"veh-{i}", vtype, direction, i + 1))

        def _send(item):
            eid, vid, vtype, direction, seq = item
            return orchestrator.ingest_telemetry(
                event_id=eid,
                vehicle_id=vid,
                vehicle_type=vtype,
                direction=direction,
                event_type="VEHICLE_ARRIVED",
                sequence_no=seq,
                event_timestamp=now,
                junction_id="junction-a",
                enable_timers=False,
            )

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(_send, tasks))

        assert all(o.status == "PROCESSED" for o in outcomes)
        assert VehicleQueueItem.objects.filter(junction=self.junction).count() == 25
        assert ProcessedEvent.objects.filter(junction=self.junction).count() == 25

        state_model = JunctionState.objects.get(junction=self.junction)
        assert SafetyValidator.is_safe(SignalState.from_dict(state_model.desired_signals))
        assert SafetyValidator.is_safe(SignalState.from_dict(state_model.actual_signals))

    @override_settings(YELLOW_DURATION_SECONDS=1, ALL_RED_DURATION_SECONDS=1)
    def test_non_blocking_timer_executes_yellow_all_red_green_sequence(self):
        # 1. Truck arrives NORTH -> immediately GREEN on NORTH_SOUTH
        r1 = self.client.post(
            "/api/telemetry/events",
            {
                "event_id": "evt-nb-1",
                "junction_id": "junction-a",
                "vehicle_id": "truck-nb-1",
                "vehicle_type": "TRUCK",
                "direction": "NORTH",
                "event_type": "VEHICLE_ARRIVED",
                "sequence_no": 1,
                "timestamp": "2026-12-06T10:00:00Z",
            },
            format="json",
        )
        assert r1.status_code == 201

        # 2. Emergency arrives EAST -> HTTP returns immediately in YELLOW (non-blocking)
        t0 = time.monotonic()
        r2 = self.client.post(
            "/api/telemetry/events",
            {
                "event_id": "evt-nb-2",
                "junction_id": "junction-a",
                "vehicle_id": "amb-nb-1",
                "vehicle_type": "EMERGENCY",
                "direction": "EAST",
                "event_type": "VEHICLE_ARRIVED",
                "sequence_no": 1,
                "timestamp": "2026-12-06T10:00:01Z",
            },
            format="json",
        )
        elapsed_http = time.monotonic() - t0
        assert r2.status_code == 201
        assert elapsed_http < 0.8  # Proves HTTP handler did NOT block on sleep()

        s_immediate = self.client.get("/api/junctions/junction-a/state").json()
        assert s_immediate["transition_phase"] == "YELLOW"
        assert s_immediate["mode"] == "EMERGENCY"

        # 3. Wait ~2.6s for non-blocking YELLOW (1s) -> ALL_RED (1s) -> GREEN (EAST_WEST) + AUTO_ACK
        deadline = time.monotonic() + 4.5
        final_state = None
        while time.monotonic() < deadline:
            st = self.client.get("/api/junctions/junction-a/state").json()
            if (
                st["transition_phase"] == "GREEN"
                and st["active_phase"] == "EAST_WEST"
                and st["actual_signals"]["EAST"] == "GREEN"
            ):
                final_state = st
                break
            time.sleep(0.2)

        assert final_state is not None, "Non-blocking timer did not complete transition to EAST_WEST GREEN"
        assert final_state["actual_signals"]["NORTH"] == "RED"
        assert final_state["actual_signals"]["SOUTH"] == "RED"
        assert final_state["actual_signals"]["EAST"] == "GREEN"
        assert final_state["actual_signals"]["WEST"] == "GREEN"

    def test_health_and_openapi_docs_endpoints(self):
        health = self.client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        schema = self.client.get("/api/schema/")
        assert schema.status_code == 200

        docs = self.client.get("/api/docs/")
        assert docs.status_code == 200

    @override_settings(DEBUG=False)
    def test_production_render_host_allowed_without_http_400(self):
        resp = self.client.get(
            "/api/health",
            HTTP_HOST="factory-traffic-bay-interlock.onrender.com",
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
