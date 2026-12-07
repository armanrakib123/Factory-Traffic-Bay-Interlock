# Metro-Style Factory Traffic & Bay Interlock Console — Full UI Redesign

> **Rule:** All API calls, hooks, props, state, and event payloads are **unchanged**. Only the visual layer is redesigned.
> **No new dependencies.** 3D effects use pure CSS (`perspective`, `preserve-3d`, `translateZ`) + a tiny `Tilt3D` wrapper.

## Design System

| Token | Value |
|---|---|
| Background | Deep teal-navy `#07131a` with cyan/green radial glow + faint grid |
| Panels | Glassmorphism, `blur(14px)`, cyan hairline border |
| Accent | Cyan `#22d3ee` |
| Status | Green `#22c55e` · Amber `#fbbf24` · Red `#ef4444` |
| Layout | Header → 3 columns (Control Panel · Live Map · Operator Controls) → Status Bar |
| 3D / Motion | Tilt-on-hover cards, tilted road scene, animated lane dashes, glowing signal orbs, floating vehicles, fade-up entry |

## File Map

```
app/globals.css                        ← REPLACE / APPEND (design system + animations)
components/Tilt3D.jsx                  ← NEW (3D hover wrapper)
pages/DashboardPage.jsx (your page)    ← REPLACE
components/IntersectionView.jsx        ← REPLACE
components/AuditTable.jsx              ← REPLACE
components/ControllerSimulator.jsx     ← REPLACE
components/CreateJunctionModal.jsx     ← REPLACE
components/ManualControl.jsx           ← REPLACE
components/StressTestPanel.jsx         ← REPLACE
components/VehicleSimulator.jsx        ← REPLACE
```

---

## 1) `app/globals.css` (append below your Tailwind import)

```css
:root {
  --bg: #07131a;
  --panel: rgba(14, 38, 46, 0.72);
  --line: rgba(56, 189, 200, 0.18);
  --cyan: #22d3ee;
  --green: #22c55e;
  --amber: #fbbf24;
  --red: #ef4444;
}

html, body { height: 100%; }
body {
  color: #e2f4f7;
  background:
    radial-gradient(1200px 600px at 8% -10%, rgba(34, 211, 238, 0.14), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(34, 197, 94, 0.09), transparent 60%),
    var(--bg);
}

/* Scrollbars */
* { scrollbar-width: thin; scrollbar-color: rgba(34, 211, 238, 0.3) transparent; }
*::-webkit-scrollbar { width: 6px; height: 6px; }
*::-webkit-scrollbar-thumb { background: rgba(34, 211, 238, 0.3); border-radius: 99px; }

/* Background grid */
.grid-bg {
  background-image:
    linear-gradient(rgba(34, 211, 238, 0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(34, 211, 238, 0.05) 1px, transparent 1px);
  background-size: 42px 42px;
}

/* Glass panel */
.panel {
  position: relative;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 16px;
  backdrop-filter: blur(14px);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  animation: fadeUp 0.5s ease both;
}
.panel-title {
  display: flex; align-items: center; gap: 8px;
  font-size: 13px; font-weight: 700; color: #fff; letter-spacing: 0.01em;
}
.label { display: block; font-size: 11px; color: #7fa3ab; margin-bottom: 4px; }

/* 3D tilt wrapper */
.tilt-card {
  position: relative; border-radius: 16px;
  transform-style: preserve-3d; will-change: transform;
  transition: transform 0.18s ease-out;
}
.tilt-card::after {
  content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none;
  background: radial-gradient(260px circle at var(--mx, 50%) var(--my, 50%), rgba(34, 211, 238, 0.13), transparent 60%);
}

/* Buttons */
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  border-radius: 10px; border: 1px solid transparent;
  font-size: 12px; font-weight: 600; padding: 8px 12px;
  transition: all 0.2s ease; cursor: pointer;
}
.btn:hover:not(:disabled) { transform: translateY(-1px); }
.btn:disabled { opacity: 0.4; cursor: not-allowed; }
.btn-cyan  { background: rgba(34,211,238,.12); border-color: rgba(34,211,238,.4); color: #a5f3fc; }
.btn-cyan:hover:not(:disabled)  { background: rgba(34,211,238,.25); box-shadow: 0 0 18px rgba(34,211,238,.35); }
.btn-green { background: rgba(34,197,94,.12); border-color: rgba(34,197,94,.45); color: #86efac; }
.btn-green:hover:not(:disabled) { background: rgba(34,197,94,.25); box-shadow: 0 0 18px rgba(34,197,94,.35); }
.btn-red   { background: rgba(239,68,68,.12); border-color: rgba(239,68,68,.45); color: #fca5a5; }
.btn-red:hover:not(:disabled)   { background: rgba(239,68,68,.25); box-shadow: 0 0 18px rgba(239,68,68,.35); }
.btn-amber { background: rgba(251,191,36,.12); border-color: rgba(251,191,36,.45); color: #fde68a; }
.btn-amber:hover:not(:disabled) { background: rgba(251,191,36,.25); box-shadow: 0 0 18px rgba(251,191,36,.35); }
.btn-ghost { background: rgba(148,163,184,.08); border-color: rgba(148,163,184,.25); color: #cbd5e1; }
.btn-ghost:hover:not(:disabled) { background: rgba(148,163,184,.18); }
.btn-solid { background: linear-gradient(135deg, #06b6d4, #0ea5e9); color: #031318; border-color: transparent; }
.btn-solid:hover:not(:disabled) { box-shadow: 0 0 22px rgba(34,211,238,.55); }

/* Inputs */
.field {
  width: 100%; border-radius: 10px; border: 1px solid rgba(56,189,200,.22);
  background: rgba(5, 20, 26, 0.8); padding: 7px 10px; font-size: 12px; color: #fff; outline: none;
  transition: border-color .2s, box-shadow .2s;
}
.field:focus { border-color: var(--cyan); box-shadow: 0 0 0 3px rgba(34,211,238,.15); }

/* 3D road scene */
.scene3d { perspective: 1400px; }
.scene-plane { transform: rotateX(10deg); transform-style: preserve-3d; transition: transform .6s ease; }
.scene3d:hover .scene-plane { transform: rotateX(3deg); }
.lift { transform: translateZ(26px); }
.road-h, .road-v { position: absolute; background: rgba(8, 24, 30, 0.9); border: 1px solid rgba(34,211,238,.08); }
.road-h { left: 0; right: 0; top: 50%; height: 78px; transform: translateY(-50%); }
.road-v { top: 0; bottom: 0; left: 50%; width: 78px; transform: translateX(-50%); }
.lane-h {
  position: absolute; left: 0; right: 0; top: 50%; height: 2px; transform: translateY(-50%);
  background: repeating-linear-gradient(90deg, rgba(251,191,36,.85) 0 14px, transparent 14px 28px);
  background-size: 28px 2px; animation: laneH 1s linear infinite;
}
.lane-v {
  position: absolute; top: 0; bottom: 0; left: 50%; width: 2px; transform: translateX(-50%);
  background: repeating-linear-gradient(180deg, rgba(251,191,36,.85) 0 14px, transparent 14px 28px);
  background-size: 2px 28px; animation: laneV 1s linear infinite;
}

/* Signal orb */
.orb { width: 22px; height: 22px; border-radius: 999px; border: 2px solid; position: relative; }
.orb::after { content: ""; position: absolute; inset: -8px; border-radius: inherit; border: 1px solid currentColor; opacity: .4; animation: ring 1.8s ease-out infinite; }

/* Vehicle chip float */
.float-y { animation: floatY 3s ease-in-out infinite; }

/* Progress sweep */
.sweep { background-size: 200% 100%; animation: sweep 3s linear infinite; }

@keyframes laneH { to { background-position: 28px 0; } }
@keyframes laneV { to { background-position: 0 28px; } }
@keyframes floatY { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-3px); } }
@keyframes ring { 0% { transform: scale(.8); opacity: .6; } 100% { transform: scale(1.6); opacity: 0; } }
@keyframes fadeUp { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
@keyframes sweep { to { background-position: -200% 0; } }
@keyframes blinkDot { 50% { opacity: .3; } }
.blink { animation: blinkDot 1.2s ease-in-out infinite; }

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
```

---

## 2) `components/Tilt3D.jsx` (NEW)

```jsx
"use client";

import { useRef } from "react";

export default function Tilt3D({ children, className = "", max = 5 }) {
  const ref = useRef(null);

  const handleMove = (e) => {
    const el = ref.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5;
    const y = (e.clientY - r.top) / r.height - 0.5;
    el.style.transform = `perspective(1000px) rotateY(${x * max}deg) rotateX(${-y * max}deg)`;
    el.style.setProperty("--mx", `${(x + 0.5) * 100}%`);
    el.style.setProperty("--my", `${(y + 0.5) * 100}%`);
  };

  const handleLeave = () => {
    if (ref.current) ref.current.style.transform = "perspective(1000px) rotateX(0) rotateY(0)";
  };

  return (
    <div ref={ref} onMouseMove={handleMove} onMouseLeave={handleLeave} className={`tilt-card ${className}`}>
      {children}
    </div>
  );
}
```

---

## 3) `DashboardPage.jsx` (REPLACE)

```jsx
"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  AlertOctagon,
  Cpu,
  Factory,
  LayoutDashboard,
  Layers,
  Plus,
  RefreshCw,
  Server,
  Siren,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useJunctionConsole } from "../hooks/useJunction";
import { api } from "../services/api";
import AuditTable from "../components/AuditTable";
import ControllerSimulator from "../components/ControllerSimulator";
import CreateJunctionModal from "../components/CreateJunctionModal";
import IntersectionView from "../components/IntersectionView";
import ManualControl from "../components/ManualControl";
import StressTestPanel from "../components/StressTestPanel";
import VehicleSimulator from "../components/VehicleSimulator";
import Tilt3D from "../components/Tilt3D";

const MODE_BADGES = {
  AUTOMATIC: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  MANUAL: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  EMERGENCY: "bg-rose-600/30 text-rose-200 border-rose-500/60 animate-pulse",
  DEGRADED: "bg-red-700/30 text-red-200 border-red-500/60",
};

const CTRL_BADGES = {
  ONLINE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  PENDING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  DEGRADED: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  OFFLINE: "bg-slate-700/60 text-slate-300 border-slate-600",
};

function Clock() {
  const [now, setNow] = useState(null);
  useEffect(() => {
    setNow(new Date());
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="hidden md:flex items-center gap-2 rounded-lg border border-cyan-500/20 bg-cyan-950/30 px-3 py-1.5 font-mono text-xs text-cyan-300">
      {now ? now.toISOString().slice(11, 19) : "--:--:--"}
      <span className="text-cyan-500/70">UTC</span>
    </div>
  );
}

function Kpi({ label, children, glow }) {
  return (
    <Tilt3D>
      <div className={`panel p-3.5 ${glow || ""}`}>
        <div className="text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">{label}</div>
        {children}
      </div>
    </Tilt3D>
  );
}

export default function DashboardPage() {
  const {
    junctions,
    selectedId,
    setSelectedId,
    junctionState,
    history,
    historyFilters,
    setHistoryFilters,
    loading,
    actionLoading,
    errorBanner,
    setErrorBanner,
    backendOffline,
    lastSyncedAt,
    refreshAll,
    executeAction,
  } = useJunctionConsole();

  const [modalOpen, setModalOpen] = useState(false);

  const handleClearVehicle = (vehicle) => {
    executeAction(() =>
      api.sendTelemetryEvent({
        event_id: `evt-clr-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        junction_id: selectedId,
        vehicle_id: vehicle.vehicle_id,
        vehicle_type: vehicle.vehicle_type,
        direction: vehicle.direction,
        event_type: "VEHICLE_CLEARED",
        sequence_no: Number(vehicle.sequence_no) + 1,
        timestamp: new Date().toISOString(),
      })
    ).catch(() => {});
  };

  const isEmergency = junctionState?.mode === "EMERGENCY";

  return (
    <div className="min-h-screen lg:h-screen flex flex-col text-slate-100">
      {/* ===== TOP HEADER ===== */}
      <header className="sticky top-0 z-30 border-b border-cyan-500/15 bg-[#06141b]/85 backdrop-blur-xl">
        <div className="px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-cyan-500/15 border border-cyan-500/40 shadow-[0_0_20px_rgba(34,211,238,0.25)]">
              <Factory className="w-5 h-5 text-cyan-300" />
            </div>
            <div>
              <h1 className="text-base sm:text-lg font-bold text-white tracking-tight leading-tight">
                Factory Traffic & Bay Interlock Console
              </h1>
              <p className="text-[11px] text-slate-400">
                CSI Smart Tech · Industrial IoT Signal Control & PLC Interlock
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              className="field !w-auto font-semibold"
            >
              {junctions.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.name} ({j.id})
                </option>
              ))}
            </select>

            <Clock />

            <button
              type="button"
              onClick={() => refreshAll(selectedId, historyFilters)}
              className="btn btn-ghost"
              title="Refresh immediately"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${actionLoading ? "animate-spin" : ""}`} />
              {lastSyncedAt ? lastSyncedAt.toLocaleTimeString() : "Sync"}
            </button>

            {isEmergency && (
              <span className="inline-flex items-center gap-2 rounded-lg border border-rose-500/60 bg-rose-950/60 px-3 py-1.5 text-xs font-bold text-rose-300 animate-pulse shadow-[0_0_22px_rgba(244,63,94,0.35)]">
                <Siren className="w-4 h-4" />
                Emergency Mode
              </span>
            )}

            <span
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                backendOffline
                  ? "bg-rose-500/20 text-rose-300 border-rose-500/40"
                  : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
              }`}
            >
              {backendOffline ? <WifiOff className="w-3 h-3" /> : <Wifi className="w-3 h-3" />}
              {backendOffline ? "API OFFLINE" : "LIVE 1s"}
            </span>
          </div>
        </div>
      </header>

      {/* ===== 3-COLUMN BODY ===== */}
      <div className="flex-1 min-h-0 flex flex-col lg:flex-row">
        {/* ---- LEFT: CONTROL PANEL ---- */}
        <aside className="lg:w-80 shrink-0 border-b lg:border-b-0 lg:border-r border-cyan-500/10 bg-[#06141b]/60 p-4 space-y-4 lg:overflow-y-auto">
          <div>
            <h2 className="text-base font-bold text-white">Control Panel</h2>
            <p className="text-[11px] text-slate-400">System Configuration & Layers</p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <Kpi label="Active Junctions">
              <div className="text-2xl font-mono font-bold text-white">
                {String(junctions.length).padStart(2, "0")}
              </div>
            </Kpi>
            <Kpi label="Junction Queue">
              <div className="text-2xl font-mono font-bold text-cyan-300">
                {String(junctionState?.total_queue ?? 0).padStart(2, "0")}
              </div>
            </Kpi>
            <Kpi label="System Mode">
              <span
                className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-lg text-[11px] font-bold border ${
                  MODE_BADGES[junctionState?.mode] || MODE_BADGES.AUTOMATIC
                }`}
              >
                <Activity className="w-3.5 h-3.5" />
                {junctionState?.mode || "LOADING"}
              </span>
            </Kpi>
            <Kpi label="Controller">
              <span
                className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-lg text-[11px] font-bold border ${
                  CTRL_BADGES[junctionState?.controller_status] || CTRL_BADGES.ONLINE
                }`}
              >
                <Cpu className="w-3.5 h-3.5" />
                {junctionState?.controller_status || "ONLINE"}
              </span>
            </Kpi>
          </div>

          <nav className="space-y-1.5">
            <div className="flex items-center gap-2.5 rounded-xl bg-cyan-500/15 border border-cyan-500/30 px-3 py-2.5 text-sm font-semibold text-cyan-300">
              <LayoutDashboard className="w-4 h-4" /> Dashboard
            </div>
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="w-full flex items-center gap-2.5 rounded-xl border border-transparent hover:border-cyan-500/30 hover:bg-cyan-500/10 px-3 py-2.5 text-sm text-slate-300 transition"
            >
              <Plus className="w-4 h-4" /> New Junction
            </button>
          </nav>

          <div className="flex items-center gap-2 text-[11px] uppercase tracking-widest text-slate-500 pt-1">
            <Layers className="w-3.5 h-3.5" /> Diagnostics
          </div>

          <StressTestPanel
            junctionId={selectedId}
            onComplete={() => refreshAll(selectedId, historyFilters)}
          />
        </aside>

        {/* ---- CENTER: LIVE MAP + AUDIT ---- */}
        <main className="flex-1 min-w-0 grid-bg p-4 sm:p-5 space-y-5 lg:overflow-y-auto">
          {errorBanner && (
            <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-500/50 bg-rose-950/60 px-4 py-3 text-xs text-rose-200 backdrop-blur">
              <div className="flex items-center gap-2">
                <AlertOctagon className="w-4 h-4 text-rose-400 shrink-0" />
                <span>{errorBanner}</span>
              </div>
              <button
                type="button"
                onClick={() => setErrorBanner(null)}
                className="text-rose-300 hover:text-white font-semibold"
              >
                Dismiss
              </button>
            </div>
          )}

          {loading && !junctionState ? (
            <div className="panel p-12 text-center text-sm text-slate-400">
              <div className="mx-auto mb-4 h-8 w-8 rounded-full border-2 border-cyan-500/30 border-t-cyan-400 animate-spin" />
              Connecting to Factory Traffic Interlock Engine...
            </div>
          ) : (
            <>
              <IntersectionView
                state={junctionState}
                onClearVehicle={handleClearVehicle}
                disabled={actionLoading}
              />
              <AuditTable
                history={history}
                filters={historyFilters}
                onChangeFilters={setHistoryFilters}
              />
            </>
          )}
        </main>

        {/* ---- RIGHT: OPERATOR CONTROLS ---- */}
        <aside className="lg:w-96 shrink-0 border-t lg:border-t-0 lg:border-l border-cyan-500/10 bg-[#06141b]/60 p-4 space-y-4 lg:overflow-y-auto">
          <VehicleSimulator
            junctionId={selectedId}
            disabled={actionLoading}
            onSendTelemetry={(ev) =>
              executeAction(() => api.sendTelemetryEvent(ev)).catch(() => {})
            }
          />
          <ManualControl
            state={junctionState}
            disabled={actionLoading}
            onCommand={(cmd) =>
              executeAction(() => api.sendCommand(selectedId, cmd)).catch(() => {})
            }
          />
          <ControllerSimulator
            state={junctionState}
            disabled={actionLoading}
            onSendAck={(ack) =>
              executeAction(() => api.sendControllerAck(ack)).catch(() => {})
            }
            onConfigureSimulator={(cfg) =>
              executeAction(() => api.configureSimulator(selectedId, cfg)).catch(() => {})
            }
          />
        </aside>
      </div>

      {/* ===== BOTTOM STATUS BAR ===== */}
      <footer className="border-t border-cyan-500/15 bg-[#050f15]/95 px-4 sm:px-6 py-2 flex flex-wrap items-center justify-between gap-3 text-[11px] text-slate-400">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1.5">
            <span
              className={`w-2 h-2 rounded-full blink ${backendOffline ? "bg-rose-500" : "bg-emerald-400"}`}
            />
            {backendOffline ? "System Degraded" : "System Operational"}
          </span>
          <span className="hidden sm:flex items-center gap-1.5">
            <Server className="w-3 h-3" /> Junctions: {junctions.length}
          </span>
          <span className="hidden sm:flex items-center gap-1.5">
            <Activity className="w-3 h-3" /> Queue: {junctionState?.total_queue ?? 0}
          </span>
        </div>
        <div className="flex items-center gap-3">
          {isEmergency && (
            <span className="flex items-center gap-1 text-rose-300">
              <Siren className="w-3 h-3" /> Emergency preemption active
            </span>
          )}
          <span className="font-mono text-slate-500">v1.0 · Interlock Engine</span>
        </div>
      </footer>

      <CreateJunctionModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreate={(payload) =>
          executeAction(async () => {
            const created = await api.createJunction(payload);
            setSelectedId(created.id);
            return created;
          })
        }
      />
    </div>
  );
}
```

---

## 4) `components/IntersectionView.jsx` (REPLACE)

```jsx
"use client";

import { AlertTriangle, Clock, ShieldCheck, Truck } from "lucide-react";

const SIGNAL_STYLES = {
  GREEN: {
    orb: "bg-emerald-400 border-emerald-200 text-emerald-400 shadow-[0_0_22px_rgba(52,211,153,0.95)]",
    badge: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  },
  YELLOW: {
    orb: "bg-amber-400 border-amber-200 text-amber-400 shadow-[0_0_22px_rgba(251,191,36,0.95)]",
    badge: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  },
  RED: {
    orb: "bg-rose-500 border-rose-300 text-rose-500 shadow-[0_0_18px_rgba(244,63,94,0.7)]",
    badge: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  },
};

const VEHICLE_BADGE = {
  EMERGENCY: "bg-rose-600/30 text-rose-200 border-rose-500/60 animate-pulse",
  TRUCK: "bg-amber-500/20 text-amber-200 border-amber-500/40",
  FORKLIFT: "bg-sky-500/20 text-sky-200 border-sky-500/40",
  EMPLOYEE_VEHICLE: "bg-slate-600/30 text-slate-300 border-slate-500/40",
};

function ApproachCard({ direction, desired, actual, vehicles, onClearVehicle, disabled }) {
  const actualStyle = SIGNAL_STYLES[actual] || SIGNAL_STYLES.RED;
  const desiredStyle = SIGNAL_STYLES[desired] || SIGNAL_STYLES.RED;
  const diverged = desired !== actual;

  return (
    <div
      className={`lift relative rounded-xl border p-3.5 bg-[#071a22]/90 backdrop-blur transition hover:-translate-y-0.5 ${
        diverged
          ? "border-amber-500/70 ring-1 ring-amber-500/30 shadow-[0_0_24px_rgba(251,191,36,0.15)]"
          : "border-cyan-500/20"
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-2.5">
        <div className="flex items-center gap-3">
          <span className={`orb inline-block ${actualStyle.orb}`} title={`Actual Signal: ${actual}`} />
          <div>
            <div className="text-xs font-bold tracking-wider text-slate-100">{direction}</div>
            <div className="text-[11px] text-slate-400">
              Queue: <span className="font-semibold text-white">{vehicles.length}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-col items-end gap-1">
          <span className={`px-2 py-0.5 text-[10px] font-bold rounded border ${actualStyle.badge}`}>
            ACTUAL: {actual}
          </span>
          <span className={`px-2 py-0.5 text-[10px] font-semibold rounded border ${desiredStyle.badge}`}>
            DESIRED: {desired}
          </span>
        </div>
      </div>

      {vehicles.length === 0 ? (
        <div className="text-xs text-slate-500 italic py-1">Corridor clear — 0 queued</div>
      ) : (
        <div className="space-y-1.5 max-h-28 overflow-y-auto pr-1">
          {vehicles.map((v) => (
            <div
              key={v.vehicle_id}
              className="float-y flex items-center justify-between gap-2 text-xs bg-black/30 border border-cyan-500/10 rounded-lg px-2 py-1"
            >
              <div className="flex items-center gap-1.5 min-w-0">
                <span
                  className={`px-1.5 py-0.5 text-[10px] font-bold rounded border ${
                    VEHICLE_BADGE[v.vehicle_type] || VEHICLE_BADGE.EMPLOYEE_VEHICLE
                  }`}
                >
                  {v.vehicle_type}
                </span>
                <span className="truncate font-mono text-slate-300">{v.vehicle_id}</span>
              </div>
              <button
                type="button"
                disabled={disabled}
                onClick={() => onClearVehicle(v)}
                className="shrink-0 px-1.5 py-0.5 text-[10px] font-medium rounded bg-slate-800/80 hover:bg-emerald-600/30 text-slate-300 hover:text-emerald-200 border border-slate-700 disabled:opacity-40 transition"
                title="Dispatch VEHICLE_CLEARED event"
              >
                Clear
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function IntersectionView({ state, onClearVehicle, disabled }) {
  if (!state) return null;

  const desired = state.desired_signals || {};
  const actual = state.actual_signals || {};
  const queues = state.queues || {};
  const phaseScores = state.phase_scores || {};
  const nsScore = phaseScores.NORTH_SOUTH || {};
  const ewScore = phaseScores.EAST_WEST || {};

  const nsGreenActual = actual.NORTH === "GREEN" || actual.SOUTH === "GREEN";
  const ewGreenActual = actual.EAST === "GREEN" || actual.WEST === "GREEN";
  const conflictDetected = nsGreenActual && ewGreenActual;

  return (
    <div className="panel p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <Truck className="w-4 h-4 text-cyan-300" />
            Live Intersection Monitor — {state.name}
          </h2>
          <p className="text-xs text-slate-400">
            {state.location || "Internal Factory Corridor"} · Version #{state.version}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {conflictDetected ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/50 animate-pulse">
              <AlertTriangle className="w-3.5 h-3.5" />
              CONFLICT DETECTED
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
              <ShieldCheck className="w-3.5 h-3.5" />
              Safety Interlock Verified
            </span>
          )}
        </div>
      </div>

      {/* 3D crossroad scene */}
      <div className="scene3d">
        <div className="scene-plane relative rounded-2xl border border-cyan-500/10 bg-[#050f15]/70 p-4 overflow-hidden">
          {/* Road backdrop (decorative) */}
          <div className="hidden md:block pointer-events-none absolute inset-0">
            <div className="road-h" />
            <div className="road-v" />
            <div className="lane-h" />
            <div className="lane-v" />
          </div>

          <div className="relative grid grid-cols-1 md:grid-cols-3 gap-3 items-center">
            <div className="hidden md:block" />
            <ApproachCard
              direction="NORTH"
              desired={desired.NORTH}
              actual={actual.NORTH}
              vehicles={queues.NORTH || []}
              onClearVehicle={onClearVehicle}
              disabled={disabled}
            />
            <div className="hidden md:block" />

            <ApproachCard
              direction="WEST"
              desired={desired.WEST}
              actual={actual.WEST}
              vehicles={queues.WEST || []}
              onClearVehicle={onClearVehicle}
              disabled={disabled}
            />

            {/* Interlock Core */}
            <div
              className="lift rounded-2xl border border-cyan-400/40 bg-gradient-to-b from-[#0a2a33] to-[#06161c] p-4 text-center flex flex-col items-center justify-center min-h-[160px] shadow-[0_0_34px_rgba(34,211,238,0.22)]"
              style={{ transform: "translateZ(44px)" }}
            >
              <div className="text-[11px] uppercase tracking-widest text-cyan-300/80 mb-1">
                Interlock Core
              </div>
              <div className="text-sm font-bold text-white mb-1">{state.transition_phase}</div>
              {state.active_phase && (
                <div className="text-xs text-emerald-300 font-medium mb-1">
                  Active Axis: {state.active_phase}
                </div>
              )}
              {state.target_phase && (
                <div className="text-xs text-amber-300 font-medium mb-1">
                  Next Target: {state.target_phase}
                </div>
              )}
              {state.transition_remaining_seconds !== null &&
                state.transition_remaining_seconds !== undefined && (
                  <div className="mt-1 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-200 border border-amber-500/40 text-xs font-mono font-bold">
                    <Clock className="w-3.5 h-3.5" />
                    {state.transition_remaining_seconds}s clearance
                  </div>
                )}
              {state.signals_diverged && (
                <div className="mt-2 text-[11px] font-semibold text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded px-2 py-0.5 blink">
                  Desired != Actual (Awaiting PLC)
                </div>
              )}
            </div>

            <ApproachCard
              direction="EAST"
              desired={desired.EAST}
              actual={actual.EAST}
              vehicles={queues.EAST || []}
              onClearVehicle={onClearVehicle}
              disabled={disabled}
            />

            <div className="hidden md:block" />
            <ApproachCard
              direction="SOUTH"
              desired={desired.SOUTH}
              actual={actual.SOUTH}
              vehicles={queues.SOUTH || []}
              onClearVehicle={onClearVehicle}
              disabled={disabled}
            />
            <div className="hidden md:block" />
          </div>
        </div>
      </div>

      {/* Phase scoring */}
      <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-cyan-500/10">
        {[
          { label: "NORTH + SOUTH Phase Score", data: nsScore },
          { label: "EAST + WEST Phase Score", data: ewScore },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-cyan-500/15 bg-[#071a22]/70 px-3.5 py-2.5 flex items-center justify-between hover:border-cyan-400/40 transition"
          >
            <div>
              <div className="text-xs font-semibold text-slate-200">{item.label}</div>
              <div className="text-[11px] text-slate-400">
                Q={item.data.total_queue_size || 0} · P={item.data.max_priority || 0} · Wait=
                {item.data.max_wait_seconds || 0}s · Starvation=+{item.data.starvation_bonus || 0}
              </div>
            </div>
            <div className="text-xl font-mono font-bold text-cyan-300 drop-shadow-[0_0_8px_rgba(34,211,238,0.6)]">
              {item.data.total_score ?? 0}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
```

---

## 5) `components/AuditTable.jsx` (REPLACE)

```jsx
"use client";

import { History } from "lucide-react";

const EVENT_OPTIONS = [
  "",
  "VEHICLE_ARRIVED",
  "VEHICLE_CLEARED",
  "TRANSITION_YELLOW",
  "TRANSITION_ALL_RED",
  "TRANSITION_GREEN",
  "EMERGENCY_PREEMPTION",
  "EMERGENCY_CLEARED",
  "MANUAL_GREEN_REQUEST",
  "RETURN_TO_AUTOMATIC",
  "CONTROLLER_ACK",
  "CONTROLLER_NACK",
  "CONTROLLER_OFFLINE",
  "CONTROLLER_TIMEOUT",
  "CRASH_RECOVERY_DEGRADED",
  "FAIL_SAFE_RECOVERED",
  "STALE_SEQUENCE_IGNORED",
  "QUEUE_UNDERFLOW_REJECTED",
];

const MODE_CHIP = {
  AUTOMATIC: "bg-emerald-500/15 text-emerald-300",
  MANUAL: "bg-amber-500/15 text-amber-300",
  EMERGENCY: "bg-rose-500/20 text-rose-300",
  DEGRADED: "bg-red-700/30 text-red-200",
};

export default function AuditTable({ history, filters, onChangeFilters }) {
  return (
    <div className="panel p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h3 className="panel-title">
          <History className="w-4 h-4 text-cyan-300" />
          Immutable Audit & Event History ({history.length})
        </h3>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filters.event_type}
            onChange={(e) => onChangeFilters({ ...filters, event_type: e.target.value })}
            className="field !w-auto"
          >
            <option value="">All Event Types</option>
            {EVENT_OPTIONS.filter(Boolean).map((ev) => (
              <option key={ev} value={ev}>
                {ev}
              </option>
            ))}
          </select>

          <select
            value={filters.direction}
            onChange={(e) => onChangeFilters({ ...filters, direction: e.target.value })}
            className="field !w-auto"
          >
            <option value="">All Directions</option>
            {["NORTH", "SOUTH", "EAST", "WEST"].map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>

          <select
            value={filters.mode}
            onChange={(e) => onChangeFilters({ ...filters, mode: e.target.value })}
            className="field !w-auto"
          >
            <option value="">All Modes</option>
            {["AUTOMATIC", "MANUAL", "EMERGENCY", "DEGRADED"].map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="overflow-x-auto max-h-80 overflow-y-auto border border-cyan-500/15 rounded-xl">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#08232c] text-cyan-200/70 sticky top-0 z-10">
            <tr>
              <th className="px-3 py-2 font-semibold">Time</th>
              <th className="px-3 py-2 font-semibold">Event Type</th>
              <th className="px-3 py-2 font-semibold">Dir</th>
              <th className="px-3 py-2 font-semibold">Mode</th>
              <th className="px-3 py-2 font-semibold">Description</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cyan-500/10">
            {history.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-3 py-6 text-center text-slate-500">
                  No audit records match the selected filters.
                </td>
              </tr>
            ) : (
              history.map((row) => (
                <tr key={row.id} className="hover:bg-cyan-500/5 transition">
                  <td className="px-3 py-2 font-mono text-[11px] text-slate-400 whitespace-nowrap">
                    {new Date(row.created_at).toLocaleTimeString()}
                  </td>
                  <td className="px-3 py-2 font-mono text-[11px] font-semibold text-cyan-300 whitespace-nowrap">
                    {row.event_type}
                  </td>
                  <td className="px-3 py-2 text-[11px] text-slate-300">{row.direction || "—"}</td>
                  <td className="px-3 py-2">
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                        MODE_CHIP[row.mode] || "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {row.mode}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-slate-300">{row.description}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
```

---

## 6) `components/ControllerSimulator.jsx` (REPLACE)

```jsx
"use client";

import { Cpu, CheckCircle2, XCircle, WifiOff, Timer } from "lucide-react";
import Tilt3D from "./Tilt3D";

const SIM_MODES = [
  { id: "AUTO_ACK", label: "Auto ACK (150ms)" },
  { id: "MANUAL_HOLD", label: "Manual Hold (Pending)" },
  { id: "DELAYED_ACK", label: "Delayed ACK (2.5s)" },
  { id: "NACK_NEXT", label: "NACK Next Command" },
  { id: "OFFLINE", label: "Controller OFFLINE" },
];

export default function ControllerSimulator({
  state,
  onSendAck,
  onConfigureSimulator,
  disabled,
}) {
  if (!state) return null;

  const pendingCmd = state.pending_command_id;

  return (
    <Tilt3D>
      <div className="panel p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="panel-title">
            <Cpu className="w-4 h-4 text-violet-400" />
            PLC Controller Simulator
          </h3>
          <span className="text-[11px] font-mono text-slate-400">
            {pendingCmd ? `Pending: ${pendingCmd}` : "No pending cmd"}
          </span>
        </div>

        <div>
          <label className="label">Simulation Mode</label>
          <select
            value={state.plc_simulation_mode || "AUTO_ACK"}
            disabled={disabled}
            onChange={(e) =>
              onConfigureSimulator({
                plc_simulation_mode: e.target.value,
                plc_ack_delay_ms: e.target.value === "DELAYED_ACK" ? 2500 : 150,
              })
            }
            className="field"
          >
            {SIM_MODES.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={disabled || !pendingCmd}
            onClick={() =>
              onSendAck({
                command_id: pendingCmd,
                junction_id: state.id,
                status: "ACK",
                reason: "Manual operator simulator ACK",
              })
            }
            className="btn btn-green"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            Send ACK
          </button>

          <button
            type="button"
            disabled={disabled || !pendingCmd}
            onClick={() =>
              onSendAck({
                command_id: pendingCmd,
                junction_id: state.id,
                status: "NACK",
                reason: "Simulated PLC hardware interlock NACK",
              })
            }
            className="btn btn-red"
          >
            <XCircle className="w-3.5 h-3.5" />
            Send NACK
          </button>

          <button
            type="button"
            disabled={disabled || !pendingCmd}
            onClick={() =>
              onSendAck({
                command_id: pendingCmd,
                junction_id: state.id,
                status: "ACK",
                delay_ms: 2500,
                reason: "Delayed ACK after 2500ms",
              })
            }
            className="btn btn-cyan"
          >
            <Timer className="w-3.5 h-3.5" />
            Delayed ACK (2.5s)
          </button>

          <button
            type="button"
            disabled={disabled}
            onClick={() =>
              onSendAck({
                command_id: pendingCmd || null,
                junction_id: state.id,
                status: "OFFLINE",
                reason: "Simulated PLC link loss",
              })
            }
            className="btn btn-ghost"
          >
            <WifiOff className="w-3.5 h-3.5" />
            Force OFFLINE
          </button>
        </div>
      </div>
    </Tilt3D>
  );
}
```

---

## 7) `components/CreateJunctionModal.jsx` (REPLACE)

```jsx
"use client";

import { useState } from "react";
import { X } from "lucide-react";

export default function CreateJunctionModal({ open, onClose, onCreate }) {
  const [name, setName] = useState("Junction B");
  const [location, setLocation] = useState("Warehouse Bay 2");
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await onCreate({ name: name.trim(), location: location.trim(), enabled: true });
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div
        className="panel w-full max-w-md p-6 shadow-[0_0_60px_rgba(34,211,238,0.18)]"
        style={{ transform: "perspective(900px) rotateX(2deg)" }}
      >
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-base font-bold text-white">Create New Factory Junction</h3>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white transition">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="label">Junction Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Junction B"
              className="field !py-2 !text-sm"
              required
            />
          </div>
          <div>
            <label className="label">Factory Location</label>
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="e.g. Loading Dock North"
              className="field !py-2 !text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="btn btn-ghost">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="btn btn-solid">
              {submitting ? "Creating..." : "Create Junction"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
```

---

## 8) `components/ManualControl.jsx` (REPLACE)

```jsx
"use client";

import { Hand, RotateCcw, ShieldAlert } from "lucide-react";
import Tilt3D from "./Tilt3D";

export default function ManualControl({ state, onCommand, disabled }) {
  if (!state) return null;

  const isEmergency = state.mode === "EMERGENCY";
  const isDegraded = state.mode === "DEGRADED";
  const isTransitioning =
    state.transition_phase === "YELLOW" || state.transition_phase === "ALL_RED";

  const manualDisabled = disabled || isEmergency || isDegraded || isTransitioning;

  return (
    <Tilt3D>
      <div className="panel p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="panel-title">
            <Hand className="w-4 h-4 text-amber-400" />
            Manual Override Arbitration
          </h3>
          <span className="text-[11px] text-slate-400">Intent-only API</span>
        </div>

        <p className="text-[11px] text-slate-400">
          Submits <code className="text-cyan-200">MANUAL_GREEN_REQUEST</code> intents. Raw signal
          writes are blocked by Safety Invariant #3.
        </p>

        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={manualDisabled}
            onClick={() => onCommand({ command: "MANUAL_GREEN_REQUEST", direction: "NORTH" })}
            className="btn btn-green"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            Request N+S Green
          </button>
          <button
            type="button"
            disabled={manualDisabled}
            onClick={() => onCommand({ command: "MANUAL_GREEN_REQUEST", direction: "EAST" })}
            className="btn btn-amber"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
            Request E+W Green
          </button>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            disabled={disabled || isEmergency || isDegraded || state.mode !== "MANUAL"}
            onClick={() => onCommand({ command: "RETURN_TO_AUTOMATIC" })}
            className="btn btn-ghost"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Return to Auto
          </button>

          <button
            type="button"
            disabled={disabled || !isDegraded || state.controller_status === "OFFLINE"}
            onClick={() => onCommand({ command: "RESET_FAIL_SAFE" })}
            className="btn btn-cyan"
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            Reset Fail-Safe
          </button>
        </div>
      </div>
    </Tilt3D>
  );
}
```

---

## 9) `components/StressTestPanel.jsx` (REPLACE)

> Logic (5 concurrent calls, `Promise.allSettled`, invariant check) is identical.

```jsx
"use client";

import { useState } from "react";
import { Zap, ShieldCheck } from "lucide-react";
import { api } from "../services/api";
import Tilt3D from "./Tilt3D";

export default function StressTestPanel({ junctionId, onComplete }) {
  const [running, setRunning] = useState(false);
  const [report, setReport] = useState(null);

  const runConcurrentStressTest = async () => {
    setRunning(true);
    const ts = new Date().toISOString();
    const uid = Date.now().toString().slice(-5);

    const calls = [
      {
        label: "1. Truck Arrived (NORTH)",
        run: () =>
          api.sendTelemetryEvent({
            event_id: `stress-truck-${uid}`,
            junction_id: junctionId,
            vehicle_id: `stress-truck-${uid}`,
            vehicle_type: "TRUCK",
            direction: "NORTH",
            event_type: "VEHICLE_ARRIVED",
            sequence_no: 1,
            timestamp: ts,
          }),
      },
      {
        label: "2. Emergency Arrived (EAST)",
        run: () =>
          api.sendTelemetryEvent({
            event_id: `stress-emg-${uid}`,
            junction_id: junctionId,
            vehicle_id: `stress-emg-${uid}`,
            vehicle_type: "EMERGENCY",
            direction: "EAST",
            event_type: "VEHICLE_ARRIVED",
            sequence_no: 1,
            timestamp: ts,
          }),
      },
      {
        label: "3. Forklift Arrived (SOUTH)",
        run: () =>
          api.sendTelemetryEvent({
            event_id: `stress-fork-${uid}`,
            junction_id: junctionId,
            vehicle_id: `stress-fork-${uid}`,
            vehicle_type: "FORKLIFT",
            direction: "SOUTH",
            event_type: "VEHICLE_ARRIVED",
            sequence_no: 1,
            timestamp: ts,
          }),
      },
      {
        label: "4. Manual Override Request (NORTH)",
        run: () =>
          api.sendCommand(junctionId, {
            command: "MANUAL_GREEN_REQUEST",
            direction: "NORTH",
          }),
      },
      {
        label: "5. Duplicate Event Replay (Truck)",
        run: () =>
          api.sendTelemetryEvent({
            event_id: `stress-truck-${uid}`,
            junction_id: junctionId,
            vehicle_id: `stress-truck-${uid}`,
            vehicle_type: "TRUCK",
            direction: "NORTH",
            event_type: "VEHICLE_ARRIVED",
            sequence_no: 1,
            timestamp: ts,
          }),
      },
    ];

    const settled = await Promise.allSettled(
      calls.map(async (c) => {
        const started = performance.now();
        try {
          const data = await c.run();
          return {
            label: c.label,
            ok: true,
            outcome: data.status || "ACCEPTED",
            detail: data.message || `mode=${data.mode}`,
            ms: Math.round(performance.now() - started),
          };
        } catch (err) {
          return {
            label: c.label,
            ok: false,
            outcome: `REJECTED (${err.status || "ERR"})`,
            detail: err.message,
            ms: Math.round(performance.now() - started),
          };
        }
      })
    );

    const latestState = await api.getJunctionState(junctionId).catch(() => null);
    const sig = latestState?.desired_signals || {};
    const nsGreen = sig.NORTH === "GREEN" || sig.SOUTH === "GREEN";
    const ewGreen = sig.EAST === "GREEN" || sig.WEST === "GREEN";

    setReport({
      rows: settled.map((s) => s.value),
      invariantSafe: !(nsGreen && ewGreen),
      modeAfter: latestState?.mode || "UNKNOWN",
      phaseAfter: latestState?.transition_phase || "UNKNOWN",
    });

    setRunning(false);
    if (onComplete) await onComplete();
  };

  return (
    <Tilt3D>
      <div className="panel !border-indigo-500/30 !bg-indigo-950/30 p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="panel-title">
              <Zap className="w-4 h-4 text-indigo-300" />
              Concurrent Stress Test
            </h3>
            <p className="text-[11px] text-slate-400 mt-0.5">
              Fires 5 simultaneous telemetry, duplicate, emergency, and manual events.
            </p>
          </div>

          <button
            type="button"
            disabled={running}
            onClick={runConcurrentStressTest}
            className="btn btn-solid shrink-0 !from-indigo-500 !to-violet-500 !text-white"
            style={{ background: "linear-gradient(135deg,#6366f1,#8b5cf6)", color: "#fff" }}
          >
            {running ? "Firing Burst..." : "Run Stress Test"}
          </button>
        </div>

        {running && (
          <div
            className="sweep h-1 rounded-full"
            style={{ backgroundImage: "linear-gradient(90deg,#6366f1,#22d3ee,#6366f1)" }}
          />
        )}

        {report && (
          <div className="space-y-2 pt-2 border-t border-indigo-500/20">
            <div className="flex items-center justify-between text-xs">
              <span
                className={`inline-flex items-center gap-1.5 font-semibold ${
                  report.invariantSafe ? "text-emerald-300" : "text-rose-300"
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                No Conflicting Greens: {report.invariantSafe ? "PASSED" : "FAILED"}
              </span>
              <span className="font-mono text-slate-300">
                {report.modeAfter} / {report.phaseAfter}
              </span>
            </div>

            <div className="space-y-1">
              {report.rows.map((r) => (
                <div
                  key={r.label}
                  className="flex items-center justify-between gap-2 text-[11px] rounded-lg bg-black/30 border border-indigo-500/15 px-2.5 py-1.5"
                >
                  <span className="font-medium text-slate-200 truncate">{r.label}</span>
                  <div className="flex items-center gap-2 shrink-0">
                    <span
                      className={`px-1.5 py-0.5 rounded font-bold ${
                        r.ok
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {r.outcome}
                    </span>
                    <span className="text-slate-500 font-mono">{r.ms}ms</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </Tilt3D>
  );
}
```

---

## 10) `components/VehicleSimulator.jsx` (REPLACE)

```jsx
"use client";

import { useState } from "react";
import { PlusCircle, Siren } from "lucide-react";
import Tilt3D from "./Tilt3D";

const DIRECTIONS = ["NORTH", "SOUTH", "EAST", "WEST"];
const VEHICLE_TYPES = ["TRUCK", "FORKLIFT", "EMPLOYEE_VEHICLE", "EMERGENCY"];

export default function VehicleSimulator({ junctionId, onSendTelemetry, disabled }) {
  const [vehicleId, setVehicleId] = useState("truck-201");
  const [vehicleType, setVehicleType] = useState("TRUCK");
  const [direction, setDirection] = useState("NORTH");
  const [eventType, setEventType] = useState("VEHICLE_ARRIVED");
  const [seqMap, setSeqMap] = useState({});

  const nextSeq = (vid) => (seqMap[vid] || 0) + 1;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const vid = vehicleId.trim() || `veh-${Date.now().toString().slice(-4)}`;
    const seq = nextSeq(vid);
    setSeqMap((prev) => ({ ...prev, [vid]: seq }));

    await onSendTelemetry({
      event_id: `evt-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      junction_id: junctionId,
      vehicle_id: vid,
      vehicle_type: vehicleType,
      direction,
      event_type: eventType,
      sequence_no: seq,
      timestamp: new Date().toISOString(),
    });

    if (eventType === "VEHICLE_ARRIVED") {
      setVehicleId(`${vehicleType.toLowerCase().slice(0, 5)}-${Math.floor(100 + Math.random() * 899)}`);
    }
  };

  const dispatchEmergency = async (dir) => {
    const vid = `emg-${dir.toLowerCase()}-${Math.floor(100 + Math.random() * 899)}`;
    setSeqMap((prev) => ({ ...prev, [vid]: 1 }));
    await onSendTelemetry({
      event_id: `evt-emg-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      junction_id: junctionId,
      vehicle_id: vid,
      vehicle_type: "EMERGENCY",
      direction: dir,
      event_type: "VEHICLE_ARRIVED",
      sequence_no: 1,
      timestamp: new Date().toISOString(),
    });
  };

  return (
    <Tilt3D>
      <div className="panel p-4 space-y-4">
        <h3 className="panel-title">
          <PlusCircle className="w-4 h-4 text-emerald-400" />
          Telemetry & Vehicle Simulator
        </h3>

        <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-2.5">
          <div>
            <label className="label">Vehicle ID</label>
            <input
              type="text"
              value={vehicleId}
              onChange={(e) => setVehicleId(e.target.value)}
              className="field"
              required
            />
          </div>
          <div>
            <label className="label">Vehicle Type</label>
            <select value={vehicleType} onChange={(e) => setVehicleType(e.target.value)} className="field">
              {VEHICLE_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="label">Direction</label>
            <select value={direction} onChange={(e) => setDirection(e.target.value)} className="field">
              {DIRECTIONS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Event Type</label>
            <select value={eventType} onChange={(e) => setEventType(e.target.value)} className="field">
              <option value="VEHICLE_ARRIVED">VEHICLE_ARRIVED</option>
              <option value="VEHICLE_CLEARED">VEHICLE_CLEARED</option>
            </select>
          </div>

          <button type="submit" disabled={disabled} className="btn btn-solid col-span-2 mt-1 !py-2">
            Send Telemetry Event
          </button>
        </form>

        <div className="pt-3 border-t border-cyan-500/10">
          <div className="text-[11px] font-semibold text-rose-300 flex items-center gap-1.5 mb-2">
            <Siren className="w-3.5 h-3.5 animate-pulse" />
            Quick Emergency Preemption Trigger
          </div>
          <div className="grid grid-cols-4 gap-1.5">
            {DIRECTIONS.map((dir) => (
              <button
                key={dir}
                type="button"
                disabled={disabled}
                onClick={() => dispatchEmergency(dir)}
                className="btn btn-red !text-[11px] !px-1 !py-1.5 font-bold"
              >
                {dir}
              </button>
            ))}
          </div>
        </div>
      </div>
    </Tilt3D>
  );
}
```

---

## Quick Setup

1. `globals.css`-e section 1 paste koro (Tailwind import-er niche).
2. `components/Tilt3D.jsx` file banao.
3. Baki 8-ta file replace koro.
4. `npm run dev` — kono extra package install lagbe na (`lucide-react` already ache).

## What You Get

- **Layout:** reference image-er moto Header + Left Control Panel + Center Live Map + Right Operator Panel + Bottom Status Bar.
- **3D:** mouse-follow tilt cards, tilted road scene with `translateZ` depth (Interlock Core sobcheye upore float kore), glowing pulse-ring signal orbs.
- **Animation:** moving lane dashes, floating vehicle chips, fade-up panels, emergency pulse, stress-test progress sweep.
- **Accessibility:** `prefers-reduced-motion` support ache.
- **Logic:** `useJunctionConsole`, `api.*`, telemetry payload, sequence map, stress test, ACK/NACK, manual intent — sob 100% same.

## Optional Next Steps

- Real 3D (Three.js / react-three-fiber) intersection scene.
- Recharts diye traffic volume chart.
- Light/dark theme toggle.
