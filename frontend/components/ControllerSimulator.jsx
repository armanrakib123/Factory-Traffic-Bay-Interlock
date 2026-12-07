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
