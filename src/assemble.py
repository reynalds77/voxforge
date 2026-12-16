"""Master audio stitcher, LUFS normalizer & SRT generator for VoxForge VO.

Concatenates segment WAVs using pause_after_ms, normalizes loudness to
-16 LUFS, and exports master_vo.wav + subtitles.srt. Pure Python — no
FFmpeg dependency required.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import List

import numpy as np
import soundfile as sf


def format_srt_timestamp(seconds: float) -> str:
    """Format seconds as SRT timestamp: HH:MM:SS,mmm."""
    total_ms = int(round(seconds * 1000))
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    secs = (total_ms % 60_000) // 1_000
    millis = total_ms % 1_000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _k_weighting_filter(sr: int) -> np.ndarray:
    """Simple K-weighting high-pass filter for LUMS measurement (approx)."""
    # K-weighting is a high-shelf filter; a simple first-order high-pass
    # at ~30 Hz approximates it well enough for loudness normalization.
    fc = 30.0
    wc = 2.0 * math.pi * fc / sr
    alpha = wc / (wc + 2.0)
    return np.array([alpha, -alpha]), np.array([1.0, -(1.0 - 2.0 * alpha)])


def _measure_lufs(data: np.ndarray, sr: int) -> float:
    """Approximate integrated loudness in LUFS (K-weighted RMS)."""
    if data.ndim > 1:
        data = data.mean(axis=1)

    # Apply K-weighting high-pass
    b, a = _k_weighting_filter(sr)
    from scipy.signal import lfilter
    filtered = lfilter(b, a, data)

    # Mean square
    ms = float(np.mean(filtered ** 2))
    if ms <= 0:
        return -inf

    # Convert to LUFS (approximate, relative to full scale)
    lufs = 10.0 * math.log10(ms)
    return lufs


inf = float("inf")


def _normalize_lufs(data: np.ndarray, sr: int, target_lufs: float) -> np.ndarray:
    """Normalize loudness to target LUFS."""
    current = _measure_lufs(data, sr)
    if current == -inf or current == 0:
        return data

    gain_db = target_lufs - current
    gain_linear = 10.0 ** (gain_db / 20.0)
    return data * gain_linear


def assemble(
    manifest_path: str,
    wav_dir: str,
    out_wav: str,
    out_srt: str,
    target_lufs: float = -16.0,
) -> dict:
    """Stitch segment WAVs into master voiceover with SRT subtitles.

    Args:
        manifest_path: path to manifest.json with segments & pause_after_ms
        wav_dir: directory containing numbered segment WAV files
        out_wav: output master WAV path
        out_srt: output SRT subtitles path
        target_lufs: target loudness in LUFS (default -16)

    Returns:
        Assembly summary dict
    """
    manifest_path = Path(manifest_path)
    wav_path = Path(wav_dir)

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    segments = manifest["segments"]

    # Load all WAVs
    audio_segments: List[np.ndarray] = []
    sample_rate: Optional[int] = None
    srt_entries: List[dict] = []
    current_time = 0.0

    for idx, seg in enumerate(segments):
        seg_id = seg["id"]
        wav_file = wav_path / f"{seg_id}.wav"
        if not wav_file.exists():
            raise FileNotFoundError(f"Segment WAV not found: {wav_file}")

        data, sr = sf.read(str(wav_file), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        if sample_rate is None:
            sample_rate = sr

        duration = len(data) / sample_rate

        srt_entries.append({
            "index": idx + 1,
            "start": current_time,
            "end": current_time + duration,
            "text": seg.get("caption_text", ""),
        })

        audio_segments.append(data)
        current_time += duration

        # Add pause after (except for last segment)
        pause_ms = seg.get("pause_after_ms", 0)
        if pause_ms > 0 and idx < len(segments) - 1:
            pause_samples = int(sample_rate * pause_ms / 1000)
            audio_segments.append(np.zeros(pause_samples, dtype="float32"))
            current_time += pause_ms / 1000.0

    if sample_rate is None:
        raise ValueError("No audio segments found")

    # Concatenate
    master = np.concatenate(audio_segments)

    # Normalize loudness
    master = _normalize_lufs(master, sample_rate, target_lufs)

    # Prevent clipping
    peak = float(np.max(np.abs(master)))
    if peak > 0.95:
        master = master * (0.95 / peak)

    # Write master WAV
    out_wav_path = Path(out_wav)
    out_srt_path = Path(out_srt)
    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    out_srt_path.parent.mkdir(parents=True, exist_ok=True)

    sf.write(str(out_wav_path), master, sample_rate)

    # Write SRT
    with open(out_srt_path, "w", encoding="utf-8") as f:
        for entry in srt_entries:
            f.write(f"{entry['index']}\n")
            f.write(f"{format_srt_timestamp(entry['start'])} --> {format_srt_timestamp(entry['end'])}\n")
            f.write(f"{entry['text']}\n\n")

    final_duration = len(master) / sample_rate

    summary = {
        "manifest": str(manifest_path),
        "output_wav": str(out_wav_path),
        "output_srt": str(out_srt_path),
        "total_segments": len(segments),
        "duration_seconds": round(final_duration, 3),
        "sample_rate": sample_rate,
        "target_lufs": target_lufs,
    }

    print(f"Assembly complete: {out_wav_path}")
    print(f"  Segments: {len(segments)}, Duration: {final_duration:.2f}s")
    print(f"  Sample rate: {sample_rate} Hz")
    print(f"  SRT: {out_srt_path}")

    return summary
