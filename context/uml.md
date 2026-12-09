# UML Diagrams: VoxForge VO (`voxforge-vo`)

## 1. End-to-End Activity Diagram (Local + Cloud Split)

```mermaid
flowchart TD
    A[Start: Raw Explainer Script .md] --> B[Local: Run normalize.py]
    B --> C[Free LLM API: Clause Split & Tone Tagging]
    C --> D[Local: Deterministic pronunciation_map.json Pass]
    D --> E[Output: manifest.json]
    E --> F{Manual Manifest Review OK?}
    F -- No --> G[Edit spoken_text / pause_after_ms / tone]
    G --> E
    F -- Yes --> H[Local: Compute Segment Hashes & Package Episode Bundle]
    H --> I[Cloud: Start Lightning.ai T4/L4 GPU Studio]
    I --> J[Cloud: Run render_batch.py --manifest manifest.json]
    J --> K{Segment Hash Exists in Cache?}
    K -- Yes --> L[Skip Synthesis & Reuse Cached WAV]
    K -- No --> M[Synthesize WAV via Qwen3-TTS Base on CUDA]
    M --> N[Save Segment WAV + Update Cache Hash]
    L --> O{More Segments?}
    N --> O
    O -- Yes --> K
    O -- No --> P[Download WAV Bundle & Immediately Stop GPU Studio]
    P --> Q[Local: Run assemble.py for QC, Stitching & LUFS Normalization]
    Q --> R{Any Line Sounds Off?}
    R -- Yes --> S[Archive Old Take, Tweak Line in manifest.json]
    S --> I
    R -- No --> T[Final Outputs: master_vo.wav + subtitles.srt]
```

## 2. Sequence Diagram (Batch Rendering & Selective Retake Loop)

```mermaid
sequenceDiagram
    autonumber
    actor Creator
    participant LocalCLI as Local CLI (normalize / assemble)
    participant LLM as Free LLM API
    participant GPUStudio as Lightning.ai T4/L4 (render_batch.py)
    participant TTS as Qwen3-TTS Engine (CUDA)

    Creator->>LocalCLI: Provide raw_script.md
    LocalCLI->>LLM: Send script + strict JSON schema prompt
    LLM-->>LocalCLI: Return segmented clauses + tone tags
    LocalCLI->>LocalCLI: Apply pronunciation_map.json & compute SHA-256 hashes
    LocalCLI-->>Creator: Save manifest.json

    Creator->>GPUStudio: Upload episode bundle (manifest.json + voices/)
    GPUStudio->>TTS: Load Qwen3-TTS Base model into VRAM
    loop For each segment in manifest.json
        GPUStudio->>GPUStudio: Check segment hash vs output WAV
        alt Hash changed or WAV missing
            GPUStudio->>TTS: synthesize(spoken_text, ref_wav, ref_text, seed)
            TTS-->>GPUStudio: Return waveform tensor
            GPUStudio->>GPUStudio: Write NNN.wav & record hash
        else Hash unchanged
            GPUStudio->>GPUStudio: Skip segment
        end
    end
    GPUStudio-->>Creator: Download rendered WAVs & stop GPU instance

    Creator->>LocalCLI: Run assemble.py
    LocalCLI-->>Creator: Generate master_vo.wav, subtitles.srt & QC report
```

## 3. Component & Class Architecture Diagram

```mermaid
classDiagram
    class EpisodeManifest {
        +string episode_id
        +string title
        +string model_id
        +List~ScriptSegment~ segments
        +load(path) EpisodeManifest
        +save(path) void
    }

    class ScriptSegment {
        +string id
        +string caption_text
        +string spoken_text
        +string tone
        +int pause_after_ms
        +int seed
        +string content_hash
        +compute_hash(ref_hash, model_id) string
    }

    class TextNormalizer {
        +dict pronunciation_map
        +normalize_with_llm(raw_text) List~dict~
        +apply_lexicon(text) string
        +validate_clause_length(text, max_words) bool
    }

    class BaseSynthesizer {
        <<interface>>
        +load_model() void
        +synthesize(text, ref_wav, ref_text, seed, out_path) AudioMetrics
    }

    class Qwen3TTSSynthesizer {
        +string model_name
        +string device
        +string dtype
        +dict prompt_cache
        +load_model() void
        +synthesize(text, ref_wav, ref_text, seed, out_path) AudioMetrics
    }

    class AudioAssembler {
        +float target_lufs
        +run_qc(segments, wav_dir) QCReport
        +stitch(segments, wav_dir, out_wav) void
        +export_srt(segments, wav_dir, out_srt) void
    }

    EpisodeManifest "1" *-- "many" ScriptSegment
    TextNormalizer ..> EpisodeManifest : produces
    BaseSynthesizer <|-- Qwen3TTSSynthesizer
    Qwen3TTSSynthesizer ..> ScriptSegment : renders
    AudioAssembler ..> EpisodeManifest : consumes
```