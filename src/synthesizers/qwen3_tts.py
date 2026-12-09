"""Qwen3-TTS Base voice-cloning synthesizer adapter (stub)."""

from __future__ import annotations

from .base import BaseSynthesizer, AudioMetrics


class Qwen3TTSSynthesizer(BaseSynthesizer):
    def __init__(self, model_name: str = "Qwen/Qwen3-TTS-12Hz-1.7B-Base", device: str = "cuda", dtype: str = "bfloat16"):
        self.model_name = model_name
        self.device = device
        self.dtype = dtype
        self.prompt_cache: dict = {}

    def load_model(self) -> None:
        raise NotImplementedError("Qwen3-TTS model loading not yet implemented")

    def synthesize(
        self,
        text: str,
        ref_wav: str,
        ref_text: str,
        seed: int,
        out_path: str,
    ) -> AudioMetrics:
        raise NotImplementedError("Qwen3-TTS synthesis not yet implemented")
