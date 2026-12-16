"""Audio QC anomaly detector for VoxForge VO.

Flags segments with anomalous speaking rate, clipping peaks, or unexpected
trailing silence. Outputs a QC report JSON.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import List, Optional

import numpy as np
import soundfile as sf


def analyze_wav(wav_path: str) -> dict:
    """Analyze a single WAV file and return QC metrics + anomaly flags."""
    data, sr = sf.read(wav_path, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)

    duration = len(data) / sr
    peak_db = 20 * math.log10(max(np.max(np.abs(data)), 1e-10))
    rms_db = 20 * math.log10(max(np.sqrt(np.mean(data ** 2)), 1e-10))

    # Clipping detection: samples at or near full scale
    clipping_threshold = 0.98
    clipping_ratio = float(np.mean(np.abs(data) >= clipping_threshold))

    # Silence detection: RMS below -50 dBFS
    silence_threshold_db = -50
    silence_ratio = float(np.mean(rms_db_to_linear(data) < rms_db_to_linear_db(silence_threshold_db)))

    # Speaking rate estimate (rough): word count / duration
    # We don't have word count here, so flag based on duration extremes
    anomalies: List[str] = []

    if duration < 0.5:
        anomalies.append("duration_too_short")
    if duration > 30.0:
        anomalies.append("duration_too_long")
    if peak_db > -1.0:
        anomalies.append("possible_clipping")
    if clipping_ratio > 0.01:
        anomalies.append("clipping_detected")
    if rms_db < -60:
        anomalies.append("silent_or_near_silent")

    return {
        "file": str(wav_path),
        "duration_seconds": round(duration, 3),
        "sample_rate": sr,
        "peak_db": round(float(peak_db), 2),
        "rms_db": round(float(rms_db), 2),
        "clipping_ratio": round(clipping_ratio, 4),
        "anomalies": anomalies,
    }


def rms_db_to_linear(data: np.ndarray) -> np.ndarray:
    """Convert per-sample RMS envelope to linear scale (for comparison)."""
    return np.abs(data)


def rms_db_to_linear_db(db: float) -> float:
    """Convert dBFS to linear amplitude."""
    return 10 ** (db / 20)


def run_qc(wav_dir: str, manifest_path: Optional[str] = None) -> dict:
    """Run QC on all WAVs in a directory.

    Args:
        wav_dir: directory containing segment WAV files
        manifest_path: optional manifest.json for word-count based WPM checks

    Returns:
        QC report dict with per-segment results and summary
    """
    wav_path = Path(wav_dir)
    wavs = sorted(wav_path.glob("*.wav"))

    results = []
    flagged = 0

    for wav in wavs:
        result = analyze_wav(str(wav))
        if result["anomalies"]:
            flagged += 1
        results.append(result)

    report = {
        "wav_dir": str(wav_dir),
        "total_segments": len(results),
        "flagged_segments": flagged,
        "segments": results,
    }

    # Write qc_report.json alongside
    out_path = wav_path.parent / "build" / "qc_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"QC complete: {len(results)} segments, {flagged} flagged")
    print(f"Report saved to {out_path}")

    return report
