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
