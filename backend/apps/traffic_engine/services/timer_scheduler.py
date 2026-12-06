from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Callable

from django.conf import settings

logger = logging.getLogger(__name__)


class NonBlockingTransitionScheduler:
    """
    Non-blocking timer manager using daemon threading.Timer workers.
    Never blocks HTTP request threads; can optionally delegate to Celery when enabled.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._transition_timers: dict[str, threading.Timer] = {}
        self._ack_timers: dict[str, threading.Timer] = {}
        self._timeout_timers: dict[str, threading.Timer] = {}
        self._starvation_timers: dict[str, threading.Timer] = {}

    def schedule_transition(
        self,
        junction_id: str,
        deadline: datetime,
        callback: Callable[[str], None],
    ) -> None:
        if getattr(settings, "ENABLE_CELERY", False):
            try:
                from apps.traffic_engine.tasks import advance_junction_transition_task

                delay = max((deadline - datetime.now(timezone.utc)).total_seconds(), 0.05)
                advance_junction_transition_task.apply_async(args=[junction_id], countdown=delay)
                return
            except Exception as exc:
                logger.warning("Celery dispatch failed, falling back to local timer: %s", exc)

        delay_seconds = max((deadline - datetime.now(timezone.utc)).total_seconds(), 0.0) + 0.05
        with self._lock:
            existing = self._transition_timers.pop(junction_id, None)
            if existing is not None:
                existing.cancel()

            def _run() -> None:
                with self._lock:
                    self._transition_timers.pop(junction_id, None)
                try:
                    callback(junction_id)
                except Exception:
                    logger.exception("Error advancing transition timer for %s", junction_id)

            timer = threading.Timer(delay_seconds, _run)
            timer.daemon = True
            self._transition_timers[junction_id] = timer
            timer.start()

    def cancel_transition(self, junction_id: str) -> None:
        with self._lock:
            existing = self._transition_timers.pop(junction_id, None)
            if existing is not None:
                existing.cancel()

    def schedule_ack(
        self,
        command_id: str,
        delay_ms: int,
        callback: Callable[[], None],
    ) -> None:
        delay_seconds = max(delay_ms / 1000.0, 0.01)
        with self._lock:
            existing = self._ack_timers.pop(command_id, None)
            if existing is not None:
                existing.cancel()

            def _run() -> None:
                with self._lock:
                    self._ack_timers.pop(command_id, None)
                try:
                    callback()
                except Exception:
                    logger.exception("Error executing scheduled ACK for %s", command_id)

            timer = threading.Timer(delay_seconds, _run)
            timer.daemon = True
            self._ack_timers[command_id] = timer
            timer.start()

    def schedule_ack_timeout(
        self,
        junction_id: str,
        command_id: str,
        timeout_seconds: int,
        callback: Callable[[str, str], None],
    ) -> None:
        with self._lock:
            existing = self._timeout_timers.pop(junction_id, None)
            if existing is not None:
                existing.cancel()

            def _run() -> None:
                with self._lock:
                    self._timeout_timers.pop(junction_id, None)
                try:
                    callback(junction_id, command_id)
                except Exception:
                    logger.exception("Error in ACK timeout watchdog for %s/%s", junction_id, command_id)

            timer = threading.Timer(max(float(timeout_seconds), 0.1), _run)
            timer.daemon = True
            self._timeout_timers[junction_id] = timer
            timer.start()

    def cancel_ack_timeout(self, junction_id: str) -> None:
        with self._lock:
            existing = self._timeout_timers.pop(junction_id, None)
            if existing is not None:
                existing.cancel()

    def schedule_starvation_check(
        self,
        junction_id: str,
        delay_seconds: float,
        callback: Callable[[str], None],
    ) -> None:
        with self._lock:
            existing = self._starvation_timers.pop(junction_id, None)
            if existing is not None:
                existing.cancel()

            def _run() -> None:
                with self._lock:
                    self._starvation_timers.pop(junction_id, None)
                try:
                    callback(junction_id)
                except Exception:
                    logger.exception("Error in starvation check for %s", junction_id)

            timer = threading.Timer(max(delay_seconds, 1.0), _run)
            timer.daemon = True
            self._starvation_timers[junction_id] = timer
            timer.start()

    def cancel_all(self) -> None:
        with self._lock:
            for timer in list(self._transition_timers.values()):
                timer.cancel()
            for timer in list(self._ack_timers.values()):
                timer.cancel()
            for timer in list(self._timeout_timers.values()):
                timer.cancel()
            for timer in list(self._starvation_timers.values()):
                timer.cancel()
            self._transition_timers.clear()
            self._ack_timers.clear()
            self._timeout_timers.clear()
            self._starvation_timers.clear()


transition_scheduler = NonBlockingTransitionScheduler()
