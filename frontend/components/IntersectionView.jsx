"use client";

import { AlertTriangle, Clock, ShieldCheck, Truck } from "lucide-react";

const SIGNAL_STYLES = {
  GREEN: {
    dot: "bg-emerald-400 shadow-[0_0_18px_rgba(52,211,153,0.9)] border-emerald-200",
    badge: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  },
  YELLOW: {
    dot: "bg-amber-400 shadow-[0_0_18px_rgba(251,191,36,0.9)] border-amber-200",
    badge: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  },
  RED: {
    dot: "bg-rose-500 shadow-[0_0_14px_rgba(244,63,94,0.65)] border-rose-300",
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
      className={`rounded-xl border p-3.5 bg-slate-900/90 transition ${
        diverged ? "border-amber-500/70 ring-1 ring-amber-500/30" : "border-slate-700/80"
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-2.5">
        <div className="flex items-center gap-2.5">
          <span
            className={`w-5 h-5 rounded-full border-2 inline-block ${actualStyle.dot}`}
            title={`Actual Signal: ${actual}`}
          />
          <div>
            <div className="text-xs font-bold tracking-wider text-slate-200">{direction}</div>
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
              className="flex items-center justify-between gap-2 text-xs bg-slate-950/70 border border-slate-800 rounded-lg px-2 py-1"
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
                className="shrink-0 px-1.5 py-0.5 text-[10px] font-medium rounded bg-slate-800 hover:bg-emerald-600/30 text-slate-300 hover:text-emerald-200 border border-slate-700 disabled:opacity-40"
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
    <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-5 shadow-xl">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <Truck className="w-4 h-4 text-sky-400" />
            Live Intersection Monitor — {state.name}
          </h2>
          <p className="text-xs text-slate-400">
            {state.location || "Internal Factory Corridor"} · Version #{state.version}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {conflictDetected ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/50">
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

      {/* 3x3 Crossroad Layout */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-center">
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

        {/* Center Interlock Core */}
        <div className="rounded-xl border border-slate-700 bg-slate-900/95 p-4 text-center flex flex-col items-center justify-center min-h-[150px]">
          <div className="text-[11px] uppercase tracking-widest text-slate-400 mb-1">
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
            <div className="mt-2 text-[11px] font-semibold text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded px-2 py-0.5">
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

      {/* Deterministic Phase Scoring Breakdown */}
      <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-slate-800/80">
        {[
          { label: "NORTH + SOUTH Phase Score", data: nsScore },
          { label: "EAST + WEST Phase Score", data: ewScore },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-slate-800 bg-slate-900/60 px-3.5 py-2.5 flex items-center justify-between"
          >
            <div>
              <div className="text-xs font-semibold text-slate-300">{item.label}</div>
              <div className="text-[11px] text-slate-400">
                Q={item.data.total_queue_size || 0} · P={item.data.max_priority || 0} · Wait=
                {item.data.max_wait_seconds || 0}s · Starvation=+{item.data.starvation_bonus || 0}
              </div>
            </div>
            <div className="text-lg font-mono font-bold text-sky-300">
              {item.data.total_score ?? 0}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
