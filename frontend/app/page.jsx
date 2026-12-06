"use client";

import { useState } from "react";
import {
  Activity,
  AlertOctagon,
  Factory,
  Plus,
  RefreshCw,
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

const MODE_BADGES = {
  AUTOMATIC: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  MANUAL: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  EMERGENCY: "bg-rose-600/30 text-rose-200 border-rose-500/60 animate-pulse",
  DEGRADED: "bg-red-700/30 text-red-200 border-red-500/60",
};

const CTRL_BADGES = {
  ONLINE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  PENDING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  DEGRADED: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  OFFLINE: "bg-slate-700/60 text-slate-300 border-slate-600",
};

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

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100">
      {/* Top Operator Header */}
      <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-sky-500/15 border border-sky-500/30">
              <Factory className="w-5 h-5 text-sky-400" />
            </div>
            <div>
              <h1 className="text-base sm:text-lg font-bold text-white tracking-tight">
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
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
            >
              {junctions.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.name} ({j.id})
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-sky-500/40 bg-sky-600/20 hover:bg-sky-600/35 px-3 py-1.5 text-xs font-semibold text-sky-200 transition"
            >
              <Plus className="w-3.5 h-3.5" />
              New Junction
            </button>

            <button
              type="button"
              onClick={() => refreshAll(selectedId, historyFilters)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 px-2.5 py-1.5 text-xs text-slate-300"
              title="Refresh immediately"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${actionLoading ? "animate-spin" : ""}`} />
              {lastSyncedAt ? lastSyncedAt.toLocaleTimeString() : "Sync"}
            </button>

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

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-5 space-y-5">
        {/* Error / Rejection Banner */}
        {errorBanner && (
          <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-500/50 bg-rose-950/50 px-4 py-3 text-xs text-rose-200">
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

        {/* KPI Overview Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Active Junctions</div>
            <div className="text-2xl font-mono font-bold text-white mt-1">
              {String(junctions.length).padStart(2, "0")}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400">Junction Queue</div>
            <div className="text-2xl font-mono font-bold text-sky-300 mt-1">
              {String(junctionState?.total_queue ?? 0).padStart(2, "0")}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">System Mode</div>
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold border ${
                MODE_BADGES[junctionState?.mode] || MODE_BADGES.AUTOMATIC
              }`}
            >
              <Activity className="w-3.5 h-3.5" />
              {junctionState?.mode || "LOADING"}
            </span>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">
              Controller Status
            </div>
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold border ${
                CTRL_BADGES[junctionState?.controller_status] || CTRL_BADGES.ONLINE
              }`}
            >
              {junctionState?.controller_status || "ONLINE"}
            </span>
          </div>
        </div>

        {loading && !junctionState ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-12 text-center text-sm text-slate-400">
            Connecting to Factory Traffic Interlock Engine...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Left / Center: Live Intersection + Audit */}
            <div className="lg:col-span-8 space-y-5">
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
            </div>

            {/* Right: Operator Controls, Stress Test, PLC Simulator */}
            <div className="lg:col-span-4 space-y-4">
              <StressTestPanel
                junctionId={selectedId}
                onComplete={() => refreshAll(selectedId, historyFilters)}
              />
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
            </div>
          </div>
        )}
      </main>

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
