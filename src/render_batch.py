"""CUDA batch TTS runner with hash-skip caching and take archival."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import soundfile as sf

from models import EpisodeManifest, ScriptSegment
from synthesizers.qwen3_tts import Qwen3TTSSynthesizer


def compute_content_hash(
    spoken_text: str,
    tone: str,
    ref_wav_sha256: str,
    ref_text: str,
    model_id: str,
    seed: int,
) -> str:
    import hashlib

    raw = f"{spoken_text}|{tone}|{ref_wav_sha256}|{ref_text}|{model_id}|{seed}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def sha256_file(path: str) -> str:
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def archive_take(wav_path: Path, takes_dir: Path, seg_id: str) -> Optional[Path]:
    """Archive an existing WAV take before overwriting."""
    if not wav_path.exists():
        return None
    takes_dir.mkdir(parents=True, exist_ok=True)
    # Find next version number
    existing = list(takes_dir.glob(f"{seg_id}_v*.wav"))
    version = len(existing) + 1
    archive_path = takes_dir / f"{seg_id}_v{version}.wav"
    wav_path.rename(archive_path)
    return archive_path


def render_batch(
    manifest_path: str,
    voices_dir: str = "voices",
    wavs_dir_name: str = "wavs",
    takes_dir_name: str = "takes",
    force: bool = False,
    model_id_override: Optional[str] = None,
) -> dict:
    """Run batch synthesis over all segments in a manifest.

    Args:
        manifest_path: path to manifest.json
        voices_dir: base directory containing voice reference banks
        wavs_dir_name: output directory name for active renders
        takes_dir_name: directory name for archived takes
        force: re-render all segments even if cached
        model_id_override: override model_id from manifest

    Returns:
        Batch summary dict with counts and per-segment results
    """
    manifest_path = Path(manifest_path)
    episode_dir = manifest_path.parent
    manifest = EpisodeManifest.load(str(manifest_path))

    model_id = model_id_override or manifest.model_id
    voice_profile = manifest.voice_profile

    wavs_dir = episode_dir / wavs_dir_name
    takes_dir = episode_dir / takes_dir_name
    wavs_dir.mkdir(parents=True, exist_ok=True)

    results = []
    skipped = 0
    rendered = 0
    errors = 0

    synthesizer = Qwen3TTSSynthesizer(model_name=model_id)
    synthesizer.load_model()

    for seg in manifest.segments:
        seg_id = seg.id
        out_wav = wavs_dir / f"{seg_id}.wav"

        # Resolve reference files for this segment's tone
        ref_wav = Path(voices_dir) / voice_profile / f"{seg.tone}.wav"
        ref_txt = Path(voices_dir) / voice_profile / f"{seg.tone}.txt"

        if not ref_wav.exists():
            print(f"[SKIP] {seg_id}: missing reference {ref_wav}", file=sys.stderr)
            errors += 1
            results.append(
                {"id": seg_id, "status": "error", "reason": "missing reference WAV"}
            )
            continue

        if not ref_txt.exists():
            print(f"[SKIP] {seg_id}: missing reference {ref_txt}", file=sys.stderr)
            errors += 1
            results.append(
                {"id": seg_id, "status": "error", "reason": "missing reference TXT"}
            )
            continue

        ref_wav_hash = sha256_file(str(ref_wav))
        ref_text = ref_txt.read_text(encoding="utf-8").strip()

        content_hash = compute_content_hash(
            seg.spoken_text,
            seg.tone,
            ref_wav_hash,
            ref_text,
            model_id,
            seg.seed,
        )

        # Check cache
        if not force and out_wav.exists():
            # Read existing hash from sidecar or recompute
            sidecar = out_wav.with_suffix(".hash.json")
            if sidecar.exists():
                try:
                    cached = json.loads(sidecar.read_text(encoding="utf-8"))
                    if cached.get("content_hash") == content_hash:
                        print(f"[CACHE] {seg_id}: hash match, skipping")
                        skipped += 1
                        results.append(
                            {
                                "id": seg_id,
                                "status": "skipped",
                                "hash": content_hash,
                                "wav": str(out_wav),
                            }
                        )
                        continue
                except (json.JSONDecodeError, KeyError):
                    pass

        # Archive existing take before overwriting
        archived = archive_take(out_wav, takes_dir, seg_id)
        if archived:
            print(f"[ARCHIVE] {seg_id}: previous take moved to {archived}")

        try:
            metrics = synthesizer.synthesize(
                text=seg.spoken_text,
                ref_wav=str(ref_wav),
                ref_text=ref_text,
                seed=seg.seed,
                out_path=str(out_wav),
            )

            # Write hash sidecar
            sidecar = out_wav.with_suffix(".hash.json")
            sidecar.write_text(
                json.dumps(
                    {
                        "content_hash": content_hash,
                        "model_id": model_id,
                        "seed": seg.seed,
                        "tone": seg.tone,
                        "ref_wav": str(ref_wav),
                        "duration": metrics.duration_seconds,
                        "peak_db": metrics.peak_db,
                        "rms_db": metrics.rms_db,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            print(
                f"[RENDER] {seg_id}: {out_wav} "
                f"({metrics.duration_seconds}s, peak={metrics.peak_db}dB)"
            )
            rendered += 1
            results.append(
                {
                    "id": seg_id,
                    "status": "rendered",
                    "hash": content_hash,
                    "wav": str(out_wav),
                    "duration": metrics.duration_seconds,
                    "peak_db": metrics.peak_db,
                    "rms_db": metrics.rms_db,
                }
            )

        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] {seg_id}: {exc}", file=sys.stderr)
            errors += 1
            results.append({"id": seg_id, "status": "error", "reason": str(exc)})

    summary = {
        "manifest": str(manifest_path),
        "model_id": model_id,
        "voice_profile": voice_profile,
        "total": len(manifest.segments),
        "rendered": rendered,
        "skipped": skipped,
        "errors": errors,
        "results": results,
    }

    print("\n=== Batch Summary ===")
    print(f"Total:   {summary['total']}")
    print(f"Rendered: {summary['rendered']}")
    print(f"Skipped:  {summary['skipped']}")
    print(f"Errors:   {summary['errors']}")

    return summary


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Batch TTS synthesis with hash-skip caching"
    )
    parser.add_argument("manifest", help="Path to manifest.json")
    parser.add_argument(
        "--voices-dir", default="voices", help="Voice reference bank directory"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-render all segments even if cached",
    )
    parser.add_argument(
        "--model-id", default=None, help="Override model_id from manifest"
    )
    args = parser.parse_args()

    render_batch(
        manifest_path=args.manifest,
        voices_dir=args.voices_dir,
        force=args.force,
        model_id_override=args.model_id,
    )


if __name__ == "__main__":
    main()
