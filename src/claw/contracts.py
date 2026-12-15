from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


def json_text(value: Any) -> str:
    return json.dumps(asdict(value) if hasattr(value, "__dataclass_fields__") else value,
                      ensure_ascii=False, sort_keys=True)


def stable_id(*parts: str) -> str:
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


@dataclass(frozen=True)
class Attachment:
    kind: str
    reference: str
    description: str = ""


@dataclass(frozen=True)
class ChatMessage:
    message_id: str
    platform: str
    stream_id: str
    sender: str
    self_text: str
    is_self_message: bool = False
    quote_author: str = ""
    quote_text: str = ""
    quote_message_id: str = ""
    attachments: tuple[Attachment, ...] = ()
    timestamp: float = field(default_factory=time.time)
    mentioned: bool = False

    @property
    def processed_plain_text(self) -> str:
        return self.self_text

    def context_item(self) -> dict:
        return {"role": "assistant" if self.is_self_message else "user", "sender": self.sender,
                "is_self": self.is_self_message, "text": self.self_text,
                "quote": {"author": self.quote_author, "text": self.quote_text,
                          "message_id": self.quote_message_id} if self.quote_text else None,
                "attachments": [asdict(x) for x in self.attachments]}

    def memory_record(self) -> dict:
        # Quoted speech belongs to a separate event. Never flatten it into evidence.
        return {"event_id": self.message_id, "speaker": self.sender,
                "is_self_message": self.is_self_message, "text": self.self_text,
                "stream_id": self.stream_id, "timestamp": self.timestamp,
                "quote_message_id": self.quote_message_id}


class TaskStatus(StrEnum):
    CREATED = "CREATED"
    DISPATCHED = "DISPATCHED"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"
    ABSORBED = "ABSORBED"


TERMINAL = {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.TIMED_OUT, TaskStatus.CANCELLED}
TRANSITIONS = {
    TaskStatus.CREATED: {TaskStatus.DISPATCHED, TaskStatus.CANCELLED, TaskStatus.TIMED_OUT, TaskStatus.FAILED},
    TaskStatus.DISPATCHED: {TaskStatus.RUNNING, TaskStatus.CANCELLED, TaskStatus.TIMED_OUT, TaskStatus.FAILED},
    TaskStatus.RUNNING: {TaskStatus.VERIFYING, TaskStatus.FAILED, TaskStatus.TIMED_OUT, TaskStatus.CANCELLED},
    TaskStatus.VERIFYING: {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.TIMED_OUT, TaskStatus.CANCELLED},
    **{status: {TaskStatus.ABSORBED} for status in TERMINAL}, TaskStatus.ABSORBED: set(),
}


@dataclass(frozen=True)
class AcceptanceCriterion:
    kind: str
    path: str = ""
    expected: str = ""
    command: tuple[str, ...] = ()

    def validate(self) -> None:
        if self.kind not in {"file", "test", "screenshot", "dom"}:
            raise ValueError("acceptance criterion requires file/test/screenshot/DOM evidence")
        if self.kind == "test" and not self.command:
            raise ValueError("test requires an executable command")
        if self.kind != "test" and not self.path:
            raise ValueError("evidence requires a workspace-relative path")
        if self.kind == "dom" and not self.expected:
            raise ValueError("DOM criterion requires a selector")


@dataclass(frozen=True)
class SessionIntent:
    objective: str
    executor: str
    acceptance_criteria: tuple[AcceptanceCriterion, ...]
    payload: dict = field(default_factory=dict)
    enthusiasm: float = 0.7
    domain: str = "general"
    stream_id: str = ""
    timeout_seconds: float = 600

    def validate(self) -> None:
        import re
        if self.executor not in {"restricted_python", "self_pc", "codex_async"}:
            raise ValueError("unknown executor")
        if not self.objective.strip() or re.fullmatch(r"(?:了解|学习|总结|研究|探索)(?:一下|一些|关于)?.{0,24}", self.objective.strip()):
            raise ValueError("objective must describe a verifiable micro-experiment")
        if not self.acceptance_criteria:
            raise ValueError("objective acceptance criteria are required")
        for criterion in self.acceptance_criteria:
            criterion.validate()
        if not 0 <= self.enthusiasm <= 1 or not 1 <= self.timeout_seconds <= 7200:
            raise ValueError("invalid enthusiasm or deadline")

    @classmethod
    def from_dict(cls, value: dict) -> SessionIntent:
        data = dict(value)
        data["acceptance_criteria"] = tuple(AcceptanceCriterion(**{**x, "command": tuple(x.get("command", ()))})
                                             for x in data.get("acceptance_criteria", ()))
        result = cls(**data)
        result.validate()
        return result


@dataclass(frozen=True)
class SocialIntent:
    stream_id: str
    emotion: str
    points: tuple[str, ...]
    history: tuple[dict, ...] = ()
    verified_task_ids: tuple[str, ...] = ()
    artifact_paths: tuple[str, ...] = ()
    relationship_boundaries: tuple[str, ...] = ()
    # A closed speech-act vocabulary lets the host reject false completion claims.
    speech_act: str = "conversation"
    proactive: bool = False

    def __post_init__(self):
        if self.speech_act not in {"conversation", "question", "verified_result", "refusal"}:
            raise ValueError("invalid social speech act")
        if self.speech_act == "verified_result" and not self.verified_task_ids:
            raise ValueError("completed-fact speech requires verified tasks")
        if len(self.points) > 5:
            raise ValueError("social intent has too many points")
