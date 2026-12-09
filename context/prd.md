# Product Requirements Document (PRD): VoxForge VO (`voxforge-vo`)

## 1. Document Control
- **Project Name:** VoxForge VO (`voxforge-vo`)
- **Version:** 1.0.0
- **Status:** Approved for MVP Implementation
- **Target Compute:** Local CPU Workstation (Script Prep, Normalization, QC, Assembly) + Lightning.ai T4/L4 GPU Studio (Batch TTS Synthesis)

## 2. Executive Summary & Objective
VoxForge VO is a local-first, programmatic voiceover production pipeline built to generate consistent, natural-sounding cloned voiceovers for recurring YouTube explainer videos. Rather than relying on expensive commercial per-character APIs or fragile single-shot audio generation, the system decouples **script normalization**, **multi-reference voice cloning**, **hash-cached batch GPU rendering**, and **post-production audio assembly** into deterministic, file-driven stages.

## 3. Core Problems Solved
1. **Uncanny Prosody & Monotony:** Long raw scripts flatten inflection and cadence. Solved via LLM-assisted clause segmentation (10–18 words), explicit punctuation shaping, and tone-mapped reference audio clips.
2. **High "Retake Tax":** Probabilistic TTS models frequently produce awkward inflection on 10–20% of lines. Solved via atomic line IDs, deterministic content hashing, and selective delta re-rendering.
3. **Technical Jargon Mispronunciation:** Acronyms, code tokens, and numbers (`SQLite`, `FastAPI`, `OAuth`, `v2.1`) fail in standard TTS tokenizers. Solved via a two-stage normalization layer separating `caption_text` from `spoken_text`.
4. **Cloud GPU Credit & Storage Waste:** Leaving a Lightning.ai T4/L4 GPU active during editing or review burns monthly credits. Solved via a strict batch-only CLI workflow (`render_batch.py`) designed for rapid upload, execution, download, and immediate GPU shutdown.

## 4. Scope & Non-Goals
### In Scope (MVP)
- Multi-reference voice bank management (`voices/` directory with WAV clips + exact transcripts).
- Local LLM-based script-to-manifest converter outputting validated JSON (`manifest.json`).
- Deterministic regex/dictionary post-processor (`pronunciation_map.json`) applied after LLM formatting.
- Content-hash caching (`manifest.lock.json` / segment hashes) to skip unchanged lines during batch synthesis.
- CUDA batch inference engine supporting Qwen3-TTS (`qwen-tts`, `Base` cloning model) behind an abstract synthesizer interface.
- Local audio QC and stitching tool generating a master WAV file, timestamped SRT/JSON alignment map, and duration report.

### Out of Scope (Non-Goals)
- Real-time streaming voice synthesis or live microphone voice conversion.
- Heavy web UI or SaaS multi-tenant hosting (CLI and local JSON/Markdown artifacts only for v1).
- Cloud-hosted database dependencies (all state stored in local Git-friendly files).

## 5. Functional Requirements

| ID | Requirement | Description & Acceptance Criteria |
| :--- | :--- | :--- |
| **FR-01** | **Voice Reference Bank** | Store 3–5 clean, dry WAV clips (6–10s each, 24kHz/48kHz mono, -18 LUFS target) mapped to tone tags (`hook`, `explain`, `emphasis`, `warning`, `outro`), each paired with an exact `.txt` transcript (`ref_text`). |
| **FR-02** | **Script Normalization (LLM)** | CLI command `normalize.py` ingests raw Markdown/text scripts and calls a free-tier LLM API (e.g., Gemini free tier / Groq / OpenRouter) to split text into 10–18 word spoken clauses with punctuation cues and tone tags. |
| **FR-03** | **Deterministic Lexicon Pass** | Post-LLM Python pass applies `pronunciation_map.json` rules to generate `spoken_text` while preserving clean `caption_text`. Must run deterministically without LLM drift. |
| **FR-04** | **Hash-Based Delta Caching** | Compute a SHA-256 hash per segment over `(spoken_text, tone, ref_wav_hash, model_id, seed)`. Batch renderer skips segments whose output `.wav` matches the current hash unless `--force` is passed. |
| **FR-05** | **Batch GPU Synthesis** | CLI command `render_batch.py` loads the TTS model once in `bfloat16`/`float16` on CUDA, iterates through pending segments, writes numbered `.wav` files (`001.wav`), and logs timing/errors. |
| **FR-06** | **Take Versioning** | When regenerating a flagged segment, archive the prior take (`takes/014_v1.wav`) before writing the new take so regressions can be rolled back immediately. |
| **FR-07** | **Audio QC & Stitching** | CLI command `assemble.py` flags abnormal durations (too short/long relative to word count) or clipping, inserts configurable `pause_after_ms` silences, normalizes loudness (-16 LUFS), and exports `master_vo.wav` + `subtitles.srt`. |

## 6. Non-Functional Requirements
- **Modularity:** The TTS backend must sit behind a clean Python interface (`BaseSynthesizer`) so Qwen3-TTS can be swapped or supplemented without altering `manifest.json` or assembly scripts.
- **Portability:** Zero reliance on persistent cloud disk; the entire episode folder (`episodes/<ep_slug>/`) must zip cleanly for transfer between local workstation and Lightning.ai.
- **Reproducibility:** Pin all Python dependencies (`requirements-local.txt` and `requirements-gpu.txt`) and record generation seeds in segment metadata.

## 7. Success Metrics
- Full 8–10 minute explainer script normalized locally in under 30 seconds.
- Batch GPU rendering completes in under 4 minutes on an L4 GPU (typically 5–8 minutes on a T4), allowing total GPU session duration under 10 minutes per episode.
- Selective line retakes require re-rendering only modified segments (zero full-script re-renders).