"""Abstract BaseSynthesizer interface for VoxForge VO."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AudioMetrics:
    duration_seconds: float
    peak_db: float
    rms_db: float


class BaseSynthesizer:
    """Voice-cloning synthesizer interface. Swappable backends implement this."""

    def load_model(self) -> None:
        raise NotImplementedError

    def synthesize(
        self,
        text: str,
        ref_wav: str,
        ref_text: str,
        seed: int,
        out_path: str,
    ) -> AudioMetrics:
        raise NotImplementedError
