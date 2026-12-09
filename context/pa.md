# Project Architecture: VoxForge VO (`voxforge-vo`)

## 1. Architectural Principles
1. **Compute-Domain Separation:** CPU tasks (LLM API calls, text normalization, manifest editing, audio QC, FFmpeg stitching, SRT generation) run exclusively on the local workstation. GPU tasks (neural TTS inference) run exclusively as non-interactive batch jobs on Lightning.ai T4/L4 instances.
2. **Immutable Segment Addressing:** Every spoken clause in an episode has a stable `id` (`seg_001`, `seg_002`, ...) and a deterministic `content_hash`. Editing one sentence never invalidates adjacent audio files.
3. **Dual-Text Representation:** Every segment maintains `caption_text` (clean orthographic spelling for YouTube subtitles and slide overlays) alongside `spoken_text` (phonetically shaped text optimized for TTS prosody and pronunciation).
4. **Zero Cloud State Lock-In:** All episode assets, manifests, reference audio, and rendered takes live in self-contained local directories. Lightning.ai acts purely as stateless transient compute.

---

## 2. Directory Structure

```text
voxforge-vo/
├── config/
│   ├── settings.yaml              # Model ID, default sample rate, target LUFS, LLM provider config
│   ├── tone_map.yaml              # Maps tone tags (hook, explain, emphasis) -> voice ref files
│   └── pronunciation_map.json     # Deterministic regex/token replacements for technical jargon
├── voices/
│   └── reynalds_v1/
│       ├── hook.wav               # 6-10s clean reference clip (energetic opener)
│       ├── hook.txt               # Exact verbatim transcript of hook.wav
│       ├── explain.wav            # Calm, steady explanatory cadence
│       ├── explain.txt
│       ├── emphasis.wav           # Firm, high-clarity takeaway tone
│       ├── emphasis.txt
│       ├── warning.wav            # Cautionary / edge-case tone
│       ├── warning.txt
│       ├── outro.wav              # Warm closing call-to-action tone
│       └── outro.txt
├── episodes/
│   └── ep01_missed_appointment_tracker/
│       ├── raw_script.md          # Author's original explainer script
│       ├── manifest.json          # Normalized clauses, tone tags, hashes, and pause timings
│       ├── wavs/                  # Active rendered segments (seg_001.wav, seg_002.wav, ...)
│       ├── takes/                 # Archived prior versions on retake (seg_014_v1.wav)
│       └── build/
│           ├── master_vo.wav      # Final stitched, loudness-normalized voiceover track
│           ├── subtitles.srt      # Exact time-aligned captions derived from actual WAV durations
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