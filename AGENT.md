# VoxForge VO Project Guidelines (`voxforge-vo`)

## Read the project context

Before implementation, consult the project documents in `context/`:

1. [Product requirements](context/prd.md) — product scope, requirements, and target architecture.
2. [System models](context/uml.md) — modeled components, relationships, and explicitly unresolved details.
3. [Project architecture](context/pa.md) — directory layout, architectural principles, and component modules.
4. [Progress tracker](context/pt.md) — phases, tasks, status, and execution log.
5. [Manifest example](context/manifest_example.json) — example `manifest.json` schema for an episode.
6. [Content hash specification](context/content_hash.txt) — deterministic SHA-256 segment hash formula and cache-skip logic.

Treat the context documents as planning and requirements sources, not proof that the described application or infrastructure already exists.

## Target repository layout

```
voxforge-vo/
├── config/
│   ├── settings.yaml              # Model ID, default sample rate, target LUFS, LLM provider config
│   ├── tone_map.yaml              # Maps tone tags (hook, explain, emphasis) -> voice ref files
│   └── pronunciation_map.json     # Deterministic regex/token replacements for technical jargon
├── voices/
│   └── reynalds_v1/
│       ├── hook.wav               # 6-10s clean reference clip
│       ├── hook.txt               # Exact verbatim transcript of hook.wav
│       ├── explain.wav / explain.txt
│       ├── emphasis.wav / emphasis.txt
│       ├── warning.wav / warning.txt
│       └── outro.wav / outro.txt
├── episodes/
│   └── ep01_missed_appointment_tracker/
│       ├── raw_script.md          # Author's original explainer script
│       ├── manifest.json          # Normalized clauses, tone tags, hashes, and pause timings
│       ├── wavs/                  # Active rendered segments (seg_001.wav, seg_002.wav, ...)
│       ├── takes/                 # Archived prior versions on retake (seg_014_v1.wav)
│       └── build/
│           ├── master_vo.wav      # Final stitched, loudness-normalized voiceover track
│           ├── subtitles.srt      # Exact time-aligned captions
│           └── qc_report.json     # Per-segment duration, WPM, peak dB, and anomaly flags
├── src/
│   ├── models.py                  # Pydantic schemas & SHA-256 content hashing logic
│   ├── normalize.py               # Free-LLM clause splitter + deterministic lexicon pass
│   ├── render_batch.py            # Lightning.ai CUDA batch runner with hash skip & take archival
│   ├── qc.py                      # Audio anomaly detector (silence, clipping, speaking rate)
│   ├── assemble.py                # FFmpeg/soundfile stitcher, LUFS normalizer & SRT generator
│   └── synthesizers/
│       ├── base.py                # Abstract BaseSynthesizer interface
│       └── qwen3_tts.py           # Qwen3-TTS Base voice-cloning implementation
├── requirements-local.txt         # Local CPU dependencies
├── requirements-gpu.txt           # Lightning.ai CUDA dependencies
└── README.md
```

## Core CLI commands

- `normalize.py` — ingests raw Markdown/text scripts, calls a free-tier LLM API to split text into 10–18 word spoken clauses with punctuation cues and tone tags, then applies `pronunciation_map.json` deterministically.
- `render_batch.py` — loads the TTS model once on CUDA, iterates pending segments, skips cached WAVs matching `content_hash`, writes numbered `.wav` files, archives overwritten takes into `takes/`.
- `assemble.py` — flags abnormal durations or clipping, inserts `pause_after_ms` silences, normalizes loudness (-16 LUFS), exports `master_vo.wav` + `subtitles.srt`.
- `qc.py` — detects audio anomalies (silence, clipping, speaking rate).

## Content hash (delta caching)

```
content_hash = sha256(
    f"{spoken_text}|{tone}|{ref_wav_sha256}|{ref_text}|{model_id}|{seed}"
)[:16]
```

`render_batch.py` skips synthesis for a segment when `wavs/{id}.wav` exists and its recorded hash matches `content_hash`. Editing `spoken_text`, changing `tone`, or bumping `seed` changes the hash, triggering synthesis only for that segment.

## Mandatory AI and task guardrails

- Before AI-assisted project work, read and follow the project context documents above. These documents are mandatory project instructions, not optional reference material.
- Every task must have a completed traceability record before work begins and review/validation evidence before it is marked complete. Use the progress tracker mapping index as a starting point, not as authorization for future tasks.
- The active phase and task remain the scope boundary. AI assistance, a completed checklist, or an approved decision does not authorize work in a later phase; require the applicable phase-exit evidence and explicit authorization.
- When these instructions conflict with a project source or an approval gate, stop the affected work and request clarification. Do not infer an approval or waive a gate.

## Scope and decision rules

- Trace implementation work to a PRD requirement or UML element and the active progress-tracker task and phase. Keep each task focused; do not add speculative abstractions, unrelated refactors, or future-phase work.
- Check the relevant approval and exit criteria before implementation; an approval recorded in one document does not override open, unchecked, or conflicting gates elsewhere. If authorization or source-of-truth status is ambiguous, stop and request clarification.
- Record design decisions not covered by the approved requirements, including rationale and impact.
- Treat UML items identified as unresolved or conceptual as proposals, not settled implementation requirements.

## Architecture and security guardrails

- Compute-domain separation: CPU tasks (LLM API calls, text normalization, manifest editing, audio QC, FFmpeg stitching, SRT generation) run exclusively on the local workstation. GPU tasks (neural TTS inference) run exclusively as non-interactive batch jobs on Lightning.ai T4/L4 instances.
- Immutable segment addressing: every spoken clause has a stable `id` (`seg_001`, `seg_002`, ...) and a deterministic `content_hash`. Editing one sentence never invalidates adjacent audio files.
- Dual-text representation: every segment maintains `caption_text` (clean orthographic spelling) alongside `spoken_text` (phonetically shaped text optimized for TTS prosody and pronunciation).
- Zero cloud state lock-in: all episode assets, manifests, reference audio, and rendered takes live in self-contained local directories. Lightning.ai acts purely as stateless transient compute.
- Never put secrets in source code, documentation examples, or generated artifacts.

## Implementation and verification

- Read existing code and project configuration before choosing paths, dependencies, commands, or implementation patterns. The documented repository layout is a target layout and may differ from the files currently present.
- For third-party libraries, check whether a relevant skill is available and follow the applicable skill and project-specific requirements before integrating the library.
- Make the smallest complete change that satisfies the active task. Add or update focused tests and directly related documentation.
- Verify changes with the smallest relevant available tests, lint, type-check, or build command. Report what was run and any checks that could not be run; do not claim completion without evidence.

## Functional requirements (MVP scope)

| ID | Requirement |
| :--- | :--- |
| FR-01 | Voice Reference Bank — 3–5 clean, dry WAV clips (6–10s each, 24kHz/48kHz mono, -18 LUFS target) mapped to tone tags (`hook`, `explain`, `emphasis`, `warning`, `outro`), each paired with an exact `.txt` transcript. |
| FR-02 | Script Normalization (LLM) — `normalize.py` ingests raw scripts and calls a free-tier LLM API to split text into 10–18 word spoken clauses with punctuation cues and tone tags. |
| FR-03 | Deterministic Lexicon Pass — post-LLM Python pass applies `pronunciation_map.json` rules to generate `spoken_text` while preserving clean `caption_text`. |
| FR-04 | Hash-Based Delta Caching — SHA-256 hash per segment over `(spoken_text, tone, ref_wav_hash, model_id, seed)`; batch renderer skips segments whose output `.wav` matches the current hash unless `--force` is passed. |
| FR-05 | Batch GPU Synthesis — `render_batch.py` loads the TTS model once on CUDA, iterates pending segments, writes numbered `.wav` files, and logs timing/errors. |
| FR-06 | Take Versioning — archive prior take (`takes/{id}_v1.wav`) before writing a new take so regressions can be rolled back immediately. |
| FR-07 | Audio QC & Stitching — `assemble.py` flags abnormal durations or clipping, inserts `pause_after_ms` silences, normalizes loudness (-16 LUFS), and exports `master_vo.wav` + `subtitles.srt`. |
