"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";

export function useJunctionConsole() {
  const [junctions, setJunctions] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [junctionState, setJunctionState] = useState(null);
  const [history, setHistory] = useState([]);
  const [historyFilters, setHistoryFilters] = useState({
    event_type: "",
    direction: "",
    mode: "",
  });
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState(null);
  const [backendOffline, setBackendOffline] = useState(false);
  const [lastSyncedAt, setLastSyncedAt] = useState(null);

  const refreshAll = useCallback(
    async (targetId = selectedId, filters = historyFilters) => {
      try {
        const listRes = await api.listJunctions();
        const list = listRes.junctions || [];
        setJunctions(list);

        const activeId =
          list.some((j) => j.id === targetId) ? targetId : list[0]?.id || "";
        if (!activeId) {
          setJunctionState(null);
          setHistory([]);
          return;
        }
        if (activeId !== targetId) {
          setSelectedId(activeId);
        }

        const [stateRes, histRes] = await Promise.all([
          api.getJunctionState(activeId),
          api.getJunctionHistory(activeId, { ...filters, limit: 80 }),
        ]);

        setJunctionState(stateRes);
        setHistory(histRes.history || []);
        setBackendOffline(false);
        setLastSyncedAt(new Date());
      } catch (err) {
        if (err.isNetworkError) {
          setBackendOffline(true);
          setErrorBanner(err.message);
        } else {
          setErrorBanner(err.message);
        }
      } finally {
        setLoading(false);
      }
    },
    [selectedId, historyFilters]
  );

  useEffect(() => {
    refreshAll(selectedId, historyFilters);
    const interval = setInterval(() => {
      refreshAll(selectedId, historyFilters);
    }, 1000);
    return () => clearInterval(interval);
  }, [selectedId, historyFilters, refreshAll]);

  const executeAction = useCallback(
    async (fn) => {
      setActionLoading(true);
      setErrorBanner(null);
      try {
        const res = await fn();
        await refreshAll(selectedId, historyFilters);
        return res;
      } catch (err) {
        setErrorBanner(err.message);
        if (err.isNetworkError) {
          setBackendOffline(true);
        }
        await refreshAll(selectedId, historyFilters);
        throw err;
      } finally {
        setActionLoading(false);
      }
    },
    [selectedId, historyFilters, refreshAll]
  );

  return {
    junctions,
    selectedId,
    setSelectedId,
    junctionState,
    history,
    historyFilters,
    setHistoryFilters,
    loading,
    actionLoading,
    errorBanner,
    setErrorBanner,
    backendOffline,
    lastSyncedAt,
    refreshAll,
    executeAction,
  };
}
