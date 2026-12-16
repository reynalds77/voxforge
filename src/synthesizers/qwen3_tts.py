"""Qwen3-TTS Base voice-cloning synthesizer adapter."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf
import torch

from .base import BaseSynthesizer, AudioMetrics


class Qwen3TTSSynthesizer(BaseSynthesizer):
    def __init__(
        self,
        model_name: str = "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        device: str = "cuda",
        dtype: str = "bfloat16",
    ):
        self.model_name = model_name
        self.device = device
        self.dtype = dtype
        self.prompt_cache: dict = {}
        self._model = None
        self._tokenizer = None

    def load_model(self) -> None:
        from qwen_tts import Qwen3TTSModel

        torch_dtype = getattr(torch, self.dtype, torch.bfloat16)

        self._model = Qwen3TTSModel.from_pretrained(
            self.model_name,
            dtype=torch_dtype,
            trust_remote_code=True,
            device_map="auto" if self.device == "cuda" else None,
        )

        from transformers import AutoTokenizer
        self._tokenizer = AutoTokenizer.from_pretrained(
            self.model_name,
            trust_remote_code=True,
        )

    def _ref_wav_hash(self, ref_wav: str) -> str:
        h = hashlib.sha256()
        with open(ref_wav, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()[:16]

    def _cache_key(self, ref_wav: str, ref_text: str, seed: int) -> str:
        ref_hash = self._ref_wav_hash(ref_wav)
        return f"{ref_hash}|{ref_text}|{seed}"

    def synthesize(
        self,
        text: str,
        ref_wav: str,
        ref_text: str,
        seed: int,
        out_path: str,
    ) -> AudioMetrics:
        if self._model is None or self._tokenizer is None:
            self.load_model()

        cache_key = self._cache_key(ref_wav, ref_text, seed)

        if cache_key in self.prompt_cache:
            prompt = self.prompt_cache[cache_key]
        else:
            prompt_items = self._model.create_voice_clone_prompt(
                ref_audio=ref_wav,
                ref_text=ref_text,
                x_vector_only_mode=False,
            )
            prompt = prompt_items
            self.prompt_cache[cache_key] = prompt

        torch.manual_seed(seed)
        if self.device == "cuda":
            torch.cuda.manual_seed_all(seed)

        with torch.no_grad():
            wavs, sr = self._model.generate_voice_clone(
                text=text,
                voice_clone_prompt=prompt,
                do_sample=True,
                temperature=0.8,
                top_k=50,
                top_p=0.95,
            )
            audio = wavs[0]

        out_path = str(out_path)
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(out_path, audio, sr)

        duration = len(audio) / sr
        peak_db = 20 * np.log10(np.max(np.abs(audio)) + 1e-10)
        rms_db = 20 * np.log10(np.sqrt(np.mean(audio ** 2)) + 1e-10)

        return AudioMetrics(
            duration_seconds=round(duration, 3),
            peak_db=round(float(peak_db), 2),
            rms_db=round(float(rms_db), 2),
        )
