"""Qwen3-TTS Base voice-cloning synthesizer adapter."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf
import torch
import torchaudio

from .base import BaseSynthesizer, AudioMetrics


class Qwen3TTSSynthesizer(BaseSynthesizer):
    """Qwen3-TTS Base model voice-cloning implementation."""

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
        self._processor = None

    def load_model(self) -> None:
        """Load Qwen3-TTS model into VRAM."""
        try:
            from qwen_tts import Qwen3TTSForConditionalGeneration, Qwen3TTSProcessor
        except ImportError as exc:
            raise ImportError(
                "qwen-tts not installed. Install requirements-gpu.txt to use GPU synthesis."
            ) from exc

        torch_dtype = getattr(torch, self.dtype, torch.bfloat16)

        self._processor = Qwen3TTSProcessor.from_pretrained(self.model_name)
        self._model = Qwen3TTSForConditionalGeneration.from_pretrained(
            self.model_name,
            torch_dtype=torch_dtype,
            device_map=self.device,
        )
        self._model.eval()

    def _ref_wav_hash(self, ref_wav: str) -> str:
        h = hashlib.sha256()
        with open(ref_wav, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()[:16]

    def _load_ref_audio(self, ref_wav: str, target_sr: int = 24000) -> torch.Tensor:
        waveform, sr = torchaudio.load(ref_wav)
        if sr != target_sr:
            resampler = torchaudio.transforms.Resample(sr, target_sr)
            waveform = resampler(waveform)
        if waveform.shape[0] > 1:
            waveform = waveform.mean(dim=0, keepdim=True)
        return waveform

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
        """Synthesize speech with voice cloning.

        Args:
            text: spoken_text to synthesize
            ref_wav: path to reference WAV clip for voice cloning
            ref_text: exact transcript of ref_wav
            seed: deterministic generation seed
            out_path: output WAV file path

        Returns:
            AudioMetrics with duration, peak_db, rms_db
        """
        if self._model is None or self._processor is None:
            self.load_model()

        cache_key = self._cache_key(ref_wav, ref_text, seed)

        if cache_key in self.prompt_cache:
            prompt = self.prompt_cache[cache_key]
        else:
            ref_audio = self._load_ref_audio(ref_wav)
            prompt = self._processor.prepare_voice_prompt(ref_audio, ref_text)
            self.prompt_cache[cache_key] = prompt

        torch.manual_seed(seed)
        if self.device == "cuda":
            torch.cuda.manual_seed_all(seed)

        inputs = self._processor(
            text=text,
            voice_prompt=prompt,
            return_tensors="pt",
        ).to(self.device)

        with torch.no_grad():
            outputs = self._model.generate(
                **inputs,
                torch_dtype=getattr(torch, self.dtype, torch.bfloat16),
            )

        audio = outputs.audio.cpu().numpy().squeeze()
        sr = self._model.config.sample_rate if hasattr(self._model, "config") else 24000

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
