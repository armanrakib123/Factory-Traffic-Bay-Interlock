"use client";

import { Cpu, CheckCircle2, XCircle, WifiOff, Timer } from "lucide-react";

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
    <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <Cpu className="w-4 h-4 text-violet-400" />
          PLC Controller Simulator
        </h3>
        <span className="text-[11px] font-mono text-slate-400">
          {pendingCmd ? `Pending: ${pendingCmd}` : "No pending cmd"}
        </span>
      </div>

      <div>
        <label className="block text-[11px] text-slate-400 mb-1">Simulation Mode</label>
        <select
          value={state.plc_simulation_mode || "AUTO_ACK"}
          disabled={disabled}
          onChange={(e) =>
            onConfigureSimulator({
              plc_simulation_mode: e.target.value,
              plc_ack_delay_ms: e.target.value === "DELAYED_ACK" ? 2500 : 150,
            })
          }
          className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-violet-500 focus:outline-none"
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
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-600/20 hover:bg-emerald-600/35 disabled:opacity-40 text-emerald-200 text-xs font-semibold py-1.5"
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
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-600/20 hover:bg-rose-600/35 disabled:opacity-40 text-rose-200 text-xs font-semibold py-1.5"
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
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-600/20 hover:bg-sky-600/35 disabled:opacity-40 text-sky-200 text-xs font-semibold py-1.5"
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
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-600 bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-200 text-xs font-semibold py-1.5"
        >
          <WifiOff className="w-3.5 h-3.5" />
          Force OFFLINE
        </button>
      </div>
    </div>
  );
}
