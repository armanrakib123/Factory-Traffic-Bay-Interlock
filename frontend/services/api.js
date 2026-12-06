const API_BASE = process.env.NEXT_PUBLIC_API_URL || "https://factory-traffic-bay-interlock.onrender.com";

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      cache: "no-store",
    });
  } catch (err) {
    const error = new Error("Backend API is unreachable. Ensure Django server is running on port 8000.");
    error.isNetworkError = true;
    throw error;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message =
      (data && (data.error || data.message || JSON.stringify(data.errors))) ||
      `HTTP ${response.status} error`;
    const error = new Error(message);
    error.status = response.status;
    error.payload = data;
    throw error;
  }

  return data;
}

export const api = {
  getBaseUrl: () => API_BASE,
  listJunctions: () => request("/api/junctions"),
  createJunction: (body) =>
    request("/api/junctions", { method: "POST", body: JSON.stringify(body) }),
  getJunctionState: (junctionId) => request(`/api/junctions/${junctionId}/state`),
  getJunctionHistory: (junctionId, filters = {}) => {
    const params = new URLSearchParams();
    if (filters.event_type) params.set("event_type", filters.event_type);
    if (filters.direction) params.set("direction", filters.direction);
    if (filters.mode) params.set("mode", filters.mode);
    if (filters.limit) params.set("limit", String(filters.limit));
    const qs = params.toString();
    return request(`/api/junctions/${junctionId}/history${qs ? `?${qs}` : ""}`);
  },
  sendTelemetryEvent: (event) =>
    request("/api/telemetry/events", { method: "POST", body: JSON.stringify(event) }),
  sendCommand: (junctionId, commandPayload) =>
    request(`/api/junctions/${junctionId}/commands`, {
      method: "POST",
      body: JSON.stringify(commandPayload),
    }),
  sendControllerAck: (ackPayload) =>
    request("/api/controller/ack", { method: "POST", body: JSON.stringify(ackPayload) }),
  configureSimulator: (junctionId, config) =>
    request(`/api/junctions/${junctionId}/simulator`, {
      method: "POST",
      body: JSON.stringify(config),
    }),
};
