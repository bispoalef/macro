import enum


class AutomatonState(enum.Enum):
    """Representação de Máquina de Estados Finitos (FSM) para prevenção de Race Conditions."""

    STANDBY = enum.auto()
    ENGAGING = enum.auto()
    LOOTING = enum.auto()
    NAVIGATING = enum.auto()
