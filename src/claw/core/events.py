from dataclasses import dataclass, field
import time


@dataclass(frozen=True)
class TaskOutcomeEvent:
    event_id: str
    task_id: str
    terminal_status: str
    result: dict
    verification: dict
    created_at: float = field(default_factory=time.time)


@dataclass(frozen=True)
class WakeSignal:
    signal_id: str
    source: str
    stream_id: str
    payload: dict
    created_at: float
    expires_at: float
