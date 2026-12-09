# Progress Tracker: VoxForge VO (`voxforge-vo`)

## Status Legend
- `[ ]` Not Started
- `[~]` In Progress
- `[x]` Completed
- `[!]` Blocked / Needs Review

---

## Phase 1: Repository Setup & Voice Reference Bank
- [ ] **1.1 Initialize Project Structure:** Create `voxforge-vo/` directory, initialize Git, and configure `.gitignore` (exclude large WAV renders and model weights).
- [ ] **1.2 Split Environment Dependencies:** Create `requirements-local.txt` (LLM client, pydantic, soundfile, pydub/ffmpeg-python) and `requirements-gpu.txt` (torch, qwen-tts, soundfile, numpy).
- [ ] **1.3 Record Voice Reference Bank:** Record 5 clean, dry 6–10s WAV clips (`hook.wav`, `explain.wav`, `emphasis.wav`, `warning.wav`, `outro.wav`) in a quiet environment.
- [ ] **1.4 Transcribe & Normalize Reference Clips:** Normalize reference WAVs to consistent loudness (-18 LUFS), trim leading/trailing silence, and write exact matching `.txt` transcripts (`hook.txt`, etc.).

## Phase 2: Local Script Normalization & Lexicon Pipeline
- [ ] **2.1 Define Manifest Schema:** Implement Pydantic models (`EpisodeManifest`, `ScriptSegment`) with deterministic SHA-256 content hashing.
- [ ] **2.2 Build Channel Pronunciation Lexicon:** Create `config/pronunciation_map.json` covering recurring tech/data/clinical acronyms (`SQLite`, `FastAPI`, `OpenMRS`, `DHIS2`, `ETL`, `API`, `JSON`).
- [ ] **2.3 Build LLM Script Normalizer (`src/normalize.py`):** Implement free-tier LLM prompt + parser that breaks raw explainer scripts into 10–18 word clauses with tone tags and pause durations.
- [ ] **2.4 Add Post-LLM Deterministic Guardrails:** Ensure regex lexicon replacement and punctuation cleanup run *after* the LLM step so pronunciation rules remain deterministic.

## Phase 3: Lightning.ai GPU Batch Synthesis Engine
- [ ] **3.1 Build Synthesizer Abstraction (`src/synthesizers/base.py`):** Define clean `BaseSynthesizer` interface so models stay swappable.
- [ ] **3.2 Implement Qwen3-TTS Adapter (`src/synthesizers/qwen3_tts.py`):** Implement `Qwen3-TTS` (`Base` model) inference with cached voice-clone prompts (`ref_audio` + `ref_text`) and seed control.
- [ ] **3.3 Implement Batch CLI (`src/render_batch.py`):** Build CLI runner that checks segment hashes, skips unchanged WAVs, archives overwritten takes into `takes/`, and prints a batch summary table.
- [ ] **3.4 Benchmark on Lightning.ai T4/L4:** Validate VRAM footprint, cold-start time, and per-line synthesis latency on a sample 20-line test manifest.

## Phase 4: Local Audio QC, Stitching & Video Readiness
- [ ] **4.1 Build Audio QC Checker (`src/qc.py`):** Flag segments with anomalous speaking rate (words/sec), clipping peaks, or unexpected trailing silence.
- [ ] **4.2 Build Master Stitcher & SRT Exporter (`src/assemble.py`):** Concatenate segment WAVs using `pause_after_ms`, apply -16 LUFS normalization via `ffmpeg`, and output `master_vo.wav` + `subtitles.srt`.
- [ ] **4.3 End-to-End Dry Run:** Produce a complete voiceover for Pilot Episode 01 and verify selective 2-line retake workflow.

---

## Execution Log
| Date | Milestone | Notes / Decisions |
| :--- | :--- | :--- |
| 2026-12-09 | Architecture & Docs | Initialized PRD, UML, Progress Tracker, and Project Architecture specs. |