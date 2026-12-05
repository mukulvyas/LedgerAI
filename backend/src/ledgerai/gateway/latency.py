"""Per-turn latency metering for Voice Gateway (time-to-first-audio + tool timings)."""
import time
from dataclasses import dataclass, field


@dataclass
class TurnMetrics:
    turn_id: int
    speech_end_ts: float = 0.0
    first_audio_ts: float = 0.0
    turn_complete_ts: float = 0.0
    tool_latencies_ms: dict[str, float] = field(default_factory=dict)

    @property
    def ttfa_ms(self) -> float | None:
        if self.speech_end_ts > 0 and self.first_audio_ts >= self.speech_end_ts:
            return round((self.first_audio_ts - self.speech_end_ts) * 1000.0, 1)
        return None

    @property
    def total_ms(self) -> float | None:
        if self.speech_end_ts > 0 and self.turn_complete_ts >= self.speech_end_ts:
            return round((self.turn_complete_ts - self.speech_end_ts) * 1000.0, 1)
        return None


class TurnLatencyTracker:
    """Tracks per-turn time-to-first-audio and tool execution timings."""

    def __init__(self) -> None:
        self._turn_counter = 0
        self.current: TurnMetrics | None = None
        self.history: list[TurnMetrics] = []

    def mark_user_input(self) -> TurnMetrics:
        if self.current is not None and self.current.first_audio_ts > 0:
            self.history.append(self.current)
        self._turn_counter += 1
        self.current = TurnMetrics(turn_id=self._turn_counter, speech_end_ts=time.monotonic())
        return self.current

    def mark_first_audio(self) -> float | None:
        if self.current is None:
            self.mark_user_input()
        assert self.current is not None
        if self.current.first_audio_ts == 0.0:
            self.current.first_audio_ts = time.monotonic()
            return self.current.ttfa_ms
        return None

    def record_tool(self, tool_name: str, elapsed_ms: float) -> None:
        if self.current is not None:
            self.current.tool_latencies_ms[tool_name] = round(elapsed_ms, 1)

    def mark_turn_complete(self) -> TurnMetrics | None:
        if self.current is None:
            return None
        self.current.turn_complete_ts = time.monotonic()
        finished = self.current
        self.history.append(finished)
        self.current = None
        return finished
