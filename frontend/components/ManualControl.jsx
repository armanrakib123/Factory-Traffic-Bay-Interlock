"use client";

import { Hand, RotateCcw, ShieldAlert } from "lucide-react";

export default function ManualControl({ state, onCommand, disabled }) {
  if (!state) return null;

  const isEmergency = state.mode === "EMERGENCY";
  const isDegraded = state.mode === "DEGRADED";
  const isTransitioning =
    state.transition_phase === "YELLOW" || state.transition_phase === "ALL_RED";

  const manualDisabled = disabled || isEmergency || isDegraded || isTransitioning;

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <Hand className="w-4 h-4 text-amber-400" />
          Manual Override Arbitration
        </h3>
        <span className="text-[11px] text-slate-400">Intent-only API</span>
      </div>

      <p className="text-[11px] text-slate-400">
        Submits <code className="text-slate-200">MANUAL_GREEN_REQUEST</code> intents. Raw signal
        writes are blocked by Safety Invariant #3.
      </p>

      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={manualDisabled}
          onClick={() => onCommand({ command: "MANUAL_GREEN_REQUEST", direction: "NORTH" })}
          className="rounded-lg border border-amber-500/40 bg-amber-500/15 hover:bg-amber-500/25 disabled:opacity-40 text-amber-200 text-xs font-semibold py-2 transition"
        >
          Request N+S Green
        </button>
        <button
          type="button"
          disabled={manualDisabled}
          onClick={() => onCommand({ command: "MANUAL_GREEN_REQUEST", direction: "EAST" })}
          className="rounded-lg border border-amber-500/40 bg-amber-500/15 hover:bg-amber-500/25 disabled:opacity-40 text-amber-200 text-xs font-semibold py-2 transition"
        >
          Request E+W Green
        </button>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={disabled || isEmergency || isDegraded || state.mode !== "MANUAL"}
          onClick={() => onCommand({ command: "RETURN_TO_AUTOMATIC" })}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-200 text-xs font-semibold py-2 transition"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Return to Auto
        </button>

        <button
          type="button"
          disabled={disabled || !isDegraded || state.controller_status === "OFFLINE"}
          onClick={() => onCommand({ command: "RESET_FAIL_SAFE" })}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-600/20 hover:bg-emerald-600/35 disabled:opacity-40 text-emerald-200 text-xs font-semibold py-2 transition"
        >
          <ShieldAlert className="w-3.5 h-3.5" />
          Reset Fail-Safe
        </button>
      </div>
    </div>
  );
}
