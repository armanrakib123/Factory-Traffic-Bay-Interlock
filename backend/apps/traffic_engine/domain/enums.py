from enum import Enum


class Direction(str, Enum):
    NORTH = "NORTH"
    SOUTH = "SOUTH"
    EAST = "EAST"
    WEST = "WEST"


class PhaseGroup(str, Enum):
    NORTH_SOUTH = "NORTH_SOUTH"
    EAST_WEST = "EAST_WEST"

    @classmethod
    def from_direction(cls, direction: Direction) -> "PhaseGroup":
        if direction in (Direction.NORTH, Direction.SOUTH):
            return cls.NORTH_SOUTH
        return cls.EAST_WEST

    @property
    def directions(self) -> tuple[Direction, Direction]:
        if self == PhaseGroup.NORTH_SOUTH:
            return (Direction.NORTH, Direction.SOUTH)
        return (Direction.EAST, Direction.WEST)

    @property
    def opposite(self) -> "PhaseGroup":
        if self == PhaseGroup.NORTH_SOUTH:
            return PhaseGroup.EAST_WEST
        return PhaseGroup.NORTH_SOUTH


class SignalColor(str, Enum):
    RED = "RED"
    YELLOW = "YELLOW"
    GREEN = "GREEN"


class VehicleType(str, Enum):
    EMERGENCY = "EMERGENCY"
    TRUCK = "TRUCK"
    FORKLIFT = "FORKLIFT"
    EMPLOYEE_VEHICLE = "EMPLOYEE_VEHICLE"

    @property
    def priority(self) -> int:
        priorities = {
            VehicleType.EMERGENCY: 4,
            VehicleType.TRUCK: 3,
            VehicleType.FORKLIFT: 2,
            VehicleType.EMPLOYEE_VEHICLE: 1,
        }
        return priorities[self]


class EventType(str, Enum):
    VEHICLE_ARRIVED = "VEHICLE_ARRIVED"
    VEHICLE_CLEARED = "VEHICLE_CLEARED"


class TrafficMode(str, Enum):
    AUTOMATIC = "AUTOMATIC"
    MANUAL = "MANUAL"
    EMERGENCY = "EMERGENCY"
    DEGRADED = "DEGRADED"


class TransitionPhase(str, Enum):
    IDLE_ALL_RED = "IDLE_ALL_RED"
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    ALL_RED = "ALL_RED"


class ControllerStatus(str, Enum):
    ONLINE = "ONLINE"
    PENDING = "PENDING"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"


class CommandIntent(str, Enum):
    MANUAL_GREEN_REQUEST = "MANUAL_GREEN_REQUEST"
    RETURN_TO_AUTOMATIC = "RETURN_TO_AUTOMATIC"
    RESET_FAIL_SAFE = "RESET_FAIL_SAFE"


class ControllerAckStatus(str, Enum):
    ACK = "ACK"
    NACK = "NACK"
    OFFLINE = "OFFLINE"
