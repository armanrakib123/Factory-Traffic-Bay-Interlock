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
