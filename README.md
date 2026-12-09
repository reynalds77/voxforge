# VoxForge VO — Local voiceover production pipeline

A local-first, programmatic voiceover pipeline for generating consistent, cloned voiceovers for recurring YouTube explainer videos.

## Directory layout

```
voxforge-vo/
├── config/               # settings.yaml, tone_map.yaml, pronunciation_map.json
├── voices/               # Voice reference bank (WAV + transcripts)
├── episodes/             # Per-episode assets (raw_script.md, manifest.json, wavs/, takes/, build/)
├── src/                  # Python CLI tools and synthesizer modules
├── requirements-local.txt
├── requirements-gpu.txt
└── README.md
```

## CLI commands

- `python src/normalize.py` — LLM script normalization + deterministic lexicon pass → `manifest.json`
- `python src/render_batch.py` — CUDA batch synthesis with hash-skip caching
- `python src/assemble.py` — QC, stitching, LUFS normalization → `master_vo.wav` + `subtitles.srt`
- `python src/qc.py` — Audio anomaly detection

See `context/` for the PRD, UML, architecture, progress tracker, and manifest example.
