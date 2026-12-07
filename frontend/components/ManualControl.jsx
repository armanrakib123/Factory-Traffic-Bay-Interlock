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
