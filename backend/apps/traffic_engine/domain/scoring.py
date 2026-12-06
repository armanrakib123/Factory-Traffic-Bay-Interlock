from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .enums import Direction, PhaseGroup, VehicleType
from .models import QueuedVehicle

QUEUE_WEIGHT = 10.0
PRIORITY_WEIGHT = 20.0
WAIT_TIME_WEIGHT = 0.5
STARVATION_THRESHOLD_SECONDS = 60.0
STARVATION_BONUS = 50.0


@dataclass(frozen=True)
class DirectionScore:
    direction: Direction
    queue_size: int
    max_priority: int
    oldest_wait_seconds: float
    starvation_bonus: float
    score: float
    has_emergency: bool


@dataclass(frozen=True)
class PhaseScoreBreakdown:
    phase: PhaseGroup
    total_score: float
    total_queue_size: int
    max_priority: int
    max_wait_seconds: float
    starvation_bonus: float
    has_emergency: bool
    direction_scores: tuple[DirectionScore, ...]


def score_direction(direction: Direction, queue: list[QueuedVehicle], now: datetime) -> DirectionScore:
    if not queue:
        return DirectionScore(
            direction=direction,
            queue_size=0,
            max_priority=0,
            oldest_wait_seconds=0.0,
            starvation_bonus=0.0,
            score=0.0,
            has_emergency=False,
        )

    queue_size = len(queue)
    max_priority = max(v.vehicle_type.priority for v in queue)
    oldest_wait = max(max((now - v.arrived_at).total_seconds(), 0.0) for v in queue)
    starvation_bonus = STARVATION_BONUS if oldest_wait >= STARVATION_THRESHOLD_SECONDS else 0.0
    has_emergency = any(v.vehicle_type == VehicleType.EMERGENCY for v in queue)

    score = (
        (queue_size * QUEUE_WEIGHT)
        + (max_priority * PRIORITY_WEIGHT)
        + (oldest_wait * WAIT_TIME_WEIGHT)
        + starvation_bonus
    )
    return DirectionScore(
        direction=direction,
        queue_size=queue_size,
        max_priority=max_priority,
        oldest_wait_seconds=round(oldest_wait, 2),
        starvation_bonus=starvation_bonus,
        score=round(score, 2),
        has_emergency=has_emergency,
    )


def score_phase(
    phase: PhaseGroup,
    queues: dict[Direction, list[QueuedVehicle]],
    now: datetime,
) -> PhaseScoreBreakdown:
    dir_scores = tuple(score_direction(d, queues.get(d, []), now) for d in phase.directions)
    total_queue_size = sum(ds.queue_size for ds in dir_scores)
    total_score = round(sum(ds.score for ds in dir_scores), 2)
    max_priority = max((ds.max_priority for ds in dir_scores), default=0)
    max_wait_seconds = max((ds.oldest_wait_seconds for ds in dir_scores), default=0.0)
    starvation_bonus = max((ds.starvation_bonus for ds in dir_scores), default=0.0)
    has_emergency = any(ds.has_emergency for ds in dir_scores)

    return PhaseScoreBreakdown(
        phase=phase,
        total_score=total_score,
        total_queue_size=total_queue_size,
        max_priority=max_priority,
        max_wait_seconds=round(max_wait_seconds, 2),
        starvation_bonus=starvation_bonus,
        has_emergency=has_emergency,
        direction_scores=dir_scores,
    )
