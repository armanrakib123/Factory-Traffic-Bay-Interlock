"use client";

import { useState } from "react";
import { X } from "lucide-react";

export default function CreateJunctionModal({ open, onClose, onCreate }) {
  const [name, setName] = useState("Junction B");
  const [location, setLocation] = useState("Warehouse Bay 2");
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await onCreate({ name: name.trim(), location: location.trim(), enabled: true });
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div
        className="panel w-full max-w-md p-6 shadow-[0_0_60px_rgba(34,211,238,0.18)]"
        style={{ transform: "perspective(900px) rotateX(2deg)" }}
      >
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-base font-bold text-white">Create New Factory Junction</h3>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white transition">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="label">Junction Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Junction B"
              className="field !py-2 !text-sm"
              required
            />
          </div>
          <div>
            <label className="label">Factory Location</label>
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="e.g. Loading Dock North"
              className="field !py-2 !text-sm"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="btn btn-ghost">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="btn btn-solid">
              {submitting ? "Creating..." : "Create Junction"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
