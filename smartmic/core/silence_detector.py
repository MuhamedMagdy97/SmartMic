from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class SilenceDetector:
    timeout_seconds: float
    threshold: float = 0.02
    last_voice_at: float | None = None

    def __post_init__(self) -> None:
        self.last_voice_at = time.monotonic()

    def process_rms(self, rms: float, now: float | None = None) -> bool:
        """Process one RMS sample; return True once silence timeout expires."""
        now = time.monotonic() if now is None else now
        if rms >= self.threshold:
            self.last_voice_at = now
            return False
        return now - (self.last_voice_at or now) >= self.timeout_seconds

    def reset(self, now: float | None = None) -> None:
        self.last_voice_at = time.monotonic() if now is None else now
