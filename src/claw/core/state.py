from dataclasses import dataclass, field


@dataclass
class ComputerSnapshot:
    captured_at: float = 0
    browser_connected: bool = False
    active_url: str = ""
    screenshot_path: str = ""
    background_jobs: list[dict] = field(default_factory=list)


@dataclass
class ClawState:
    energy: float = 0.75
    mood: str = "平静，好奇"
    current_mode: str = "idle"
    focus_depth: float = 0
    active_obsessions_count: int = 0
    computer: dict = field(default_factory=lambda: ComputerSnapshot().__dict__)
    task_stack: list[dict] = field(default_factory=list)
    plan_until: float = 0
    leisure_day: str = ""
    dreaming_day: str = ""
    self_digest: str = ""

    def validate(self):
        if not 0 <= self.energy <= 1 or not 0 <= self.focus_depth <= 1:
            raise ValueError("state values out of range")
        if not 0 <= self.active_obsessions_count <= 3:
            raise ValueError("global active obsession limit exceeded")
