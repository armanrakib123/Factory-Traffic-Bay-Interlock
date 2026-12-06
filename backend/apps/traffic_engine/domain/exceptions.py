class DomainError(Exception):
    """Base exception for framework-agnostic traffic domain errors."""


class SafetyViolationError(DomainError):
    """Raised whenever an operation would violate a hard safety invariant."""


class ConflictingGreensError(SafetyViolationError):
    """Raised if NORTH+SOUTH and EAST+WEST would be non-RED simultaneously."""


class InvalidTransitionError(SafetyViolationError):
    """Raised if an illegal phase transition (e.g. GREEN -> GREEN) is attempted."""


class DirectStateWriteError(SafetyViolationError):
    """Raised when a caller attempts to write raw signal colors directly."""


class QueueUnderflowError(DomainError):
    """Raised when a clearance event attempts to decrement an empty queue."""


class ArbitrationRejectedError(DomainError):
    """Raised when an operator command is rejected due to higher-priority mode/conflict."""


class StaleSequenceError(DomainError):
    """Raised when an out-of-order telemetry sequence number is received."""
