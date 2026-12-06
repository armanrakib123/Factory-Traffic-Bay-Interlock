"use client";

import { useState } from "react";
import { PlusCircle, Siren } from "lucide-react";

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
    <div className="rounded-2xl border border-slate-800 bg-slate-950/70 p-4 space-y-4">
      <h3 className="text-sm font-bold text-white flex items-center gap-2">
        <PlusCircle className="w-4 h-4 text-emerald-400" />
        Telemetry & Vehicle Simulator
      </h3>

      <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-2.5">
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Vehicle ID</label>
          <input
            type="text"
            value={vehicleId}
            onChange={(e) => setVehicleId(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-sky-500 focus:outline-none"
            required
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Vehicle Type</label>
          <select
            value={vehicleType}
            onChange={(e) => setVehicleType(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-sky-500 focus:outline-none"
          >
            {VEHICLE_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Direction</label>
          <select
            value={direction}
            onChange={(e) => setDirection(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-sky-500 focus:outline-none"
          >
            {DIRECTIONS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1">Event Type</label>
          <select
            value={eventType}
            onChange={(e) => setEventType(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-sky-500 focus:outline-none"
          >
            <option value="VEHICLE_ARRIVED">VEHICLE_ARRIVED</option>
            <option value="VEHICLE_CLEARED">VEHICLE_CLEARED</option>
          </select>
        </div>

        <button
          type="submit"
          disabled={disabled}
          className="col-span-2 mt-1 rounded-lg bg-sky-600 hover:bg-sky-500 disabled:opacity-40 text-white text-xs font-semibold py-2 transition"
        >
          Send Telemetry Event
        </button>
      </form>

      <div className="pt-3 border-t border-slate-800/80">
        <div className="text-[11px] font-semibold text-rose-300 flex items-center gap-1.5 mb-2">
          <Siren className="w-3.5 h-3.5" />
          Quick Emergency Preemption Trigger
        </div>
        <div className="grid grid-cols-4 gap-1.5">
          {DIRECTIONS.map((dir) => (
            <button
              key={dir}
              type="button"
              disabled={disabled}
              onClick={() => dispatchEmergency(dir)}
              className="rounded-lg border border-rose-500/40 bg-rose-600/20 hover:bg-rose-600/35 text-rose-200 text-[11px] font-bold py-1.5 disabled:opacity-40 transition"
            >
              {dir}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
