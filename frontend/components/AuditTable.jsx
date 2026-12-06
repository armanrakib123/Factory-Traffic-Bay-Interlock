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

export default function AuditTable({ history, filters, onChangeFilters }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h3 className="text-sm font-bold text-white flex items-center gap-2">
          <History className="w-4 h-4 text-sky-400" />
          Immutable Audit & Event History ({history.length})
        </h3>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filters.event_type}
            onChange={(e) => onChangeFilters({ ...filters, event_type: e.target.value })}
            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200"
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
            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200"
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
            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-200"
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

      <div className="overflow-x-auto max-h-80 overflow-y-auto border border-slate-800/80 rounded-xl">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-900/95 text-slate-400 sticky top-0">
            <tr>
              <th className="px-3 py-2 font-semibold">Time</th>
              <th className="px-3 py-2 font-semibold">Event Type</th>
              <th className="px-3 py-2 font-semibold">Dir</th>
              <th className="px-3 py-2 font-semibold">Mode</th>
              <th className="px-3 py-2 font-semibold">Description</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {history.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-3 py-6 text-center text-slate-500">
                  No audit records match the selected filters.
                </td>
              </tr>
            ) : (
              history.map((row) => (
                <tr key={row.id} className="hover:bg-slate-900/40">
                  <td className="px-3 py-2 font-mono text-[11px] text-slate-400 whitespace-nowrap">
                    {new Date(row.created_at).toLocaleTimeString()}
                  </td>
                  <td className="px-3 py-2 font-mono text-[11px] font-semibold text-sky-300 whitespace-nowrap">
                    {row.event_type}
                  </td>
                  <td className="px-3 py-2 text-[11px] text-slate-300">
                    {row.direction || "—"}
                  </td>
                  <td className="px-3 py-2">
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-slate-800 text-slate-300">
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
