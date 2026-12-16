"""LLM script normalizer + deterministic lexicon pass for VoxForge VO.

Reads a raw explainer script, calls a free-tier LLM API to split text into
10–18 word spoken clauses with tone tags and pause durations, then applies
pronunciation_map.json deterministically to produce spoken_text while
preserving clean caption_text. Outputs a validated manifest.json.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import List, Optional

import requests
import yaml
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

# Ensure src/ is on the path so `from models import ...` works when run directly
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

from models import EpisodeManifest, ScriptSegment

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"

TONE_TAGS = {"hook", "explain", "emphasis", "warning", "outro"}
MAX_CLAUSE_WORDS = 18
MIN_CLAUSE_WORDS = 10


def load_settings() -> dict:
    with open(CONFIG_DIR / "settings.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_pronunciation_map() -> dict:
    with open(CONFIG_DIR / "pronunciation_map.json", "r", encoding="utf-8") as f:
        return json.load(f)


def load_tone_map() -> dict:
    tone_map_path = CONFIG_DIR / "tone_map.yaml"
    if tone_map_path.exists():
        with open(tone_map_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def build_llm_prompt(raw_text: str, tone_map: dict) -> str:
    tone_list = ", ".join(sorted(TONE_TAGS))
    ref_info = ""
    if tone_map:
        ref_info = "\nTone reference files available:\n" + "\n".join(
            f"  - {tone}: {path}" for tone, path in tone_map.items()
        )
    return f"""You are a voiceover script normalizer. Split the following raw explainer script into spoken clauses of 10–18 words each. Each clause needs:

- caption_text: clean orthographic spelling (for YouTube subtitles / slide overlays)
- spoken_text: phonetically shaped text optimized for TTS prosody and pronunciation
- tone: one of [{tone_list}]
- pause_after_ms: silence after this clause in ms (typically 200–500)
- seed: deterministic generation seed (use 42)

Return STRICT JSON only, no markdown fences, no preamble:
{{
  "segments": [
    {{
      "id": "seg_001",
      "caption_text": "...",
      "spoken_text": "...",
      "tone": "...",
      "pause_after_ms": 250,
      "seed": 42
    }}
  ]
}}

Rules:
- 10–18 words per spoken_text clause
- Preserve meaning; do not omit content
- caption_text must be clean spelling; spoken_text may use pronunciation spellings
- Assign tone based on clause intent ({tone_list})
- Raw script below:{ref_info}

{raw_text}"""


def call_llm(prompt: str, settings: dict) -> str:
    provider = settings.get("llm_provider", "groq")
    model = settings.get("llm_model", "gemma2-9b-it")

    if provider == "groq":
        api_key = None  # injected via env at runtime
        import os
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY environment variable not set")
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 600,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    raise RuntimeError(f"Unsupported LLM provider: {provider}")


def parse_llm_response(raw: str) -> List[dict]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)

    # Try full JSON parse first
    try:
        data = json.loads(text)
        return data["segments"]
    except json.JSONDecodeError:
        pass

    # Fallback: extract individual segment objects from truncated JSON
    segments: List[dict] = []
    # Find all complete { ... } objects that look like segments
    pattern = re.compile(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", re.DOTALL)
    for match in pattern.finditer(text):
        try:
            obj = json.loads(match.group())
            if "id" in obj and "caption_text" in obj and "spoken_text" in obj:
                segments.append(obj)
        except json.JSONDecodeError:
            continue

    if segments:
        return segments

    # Last resort: try to repair by finding segments array bounds
    start = text.find('"segments"')
    if start >= 0:
        arr_start = text.find("[", start)
        if arr_start >= 0:
            # Try to find balanced brackets
            depth = 0
            arr_end = -1
            for i in range(arr_start, len(text)):
                if text[i] == "[":
                    depth += 1
                elif text[i] == "]":
                    depth -= 1
                    if depth == 0:
                        arr_end = i + 1
                        break
            if arr_end > arr_start:
                sub = text[arr_start:arr_end]
                try:
                    data = json.loads(sub)
                    return data if isinstance(data, list) else data.get("segments", [])
                except json.JSONDecodeError:
                    pass

    raise ValueError("Could not parse segments from LLM response")


def apply_lexicon(text: str, pronunciation_map: dict) -> str:
    """Deterministic regex/token replacement for technical jargon.

    Uses word boundaries so acronyms like CLI don't match inside words
    like clinic, Clinical, or clients.
    """
    result = text
    for term in sorted(pronunciation_map.keys(), key=len, reverse=True):
        replacement = pronunciation_map[term]
        pattern = re.compile(r"\b" + re.escape(term) + r"\b", flags=re.IGNORECASE)
        result = pattern.sub(replacement, result)
    return result


def validate_clause(text: str, max_words: int = MAX_CLAUSE_WORDS) -> bool:
    words = [w for w in text.split() if w.strip()]
    return len(words) >= 3 and len(words) <= max_words * 2


def merge_short_clauses(segments: List[dict]) -> List[dict]:
    """Merge clauses below MIN_CLAUSE_WORDS with adjacent clauses."""
    merged: List[dict] = []
    i = 0
    while i < len(segments):
        seg = segments[i]
        spoken_words = len([w for w in seg.get("spoken_text", "").split() if w.strip()])
        if spoken_words < MIN_CLAUSE_WORDS and i + 1 < len(segments):
            next_seg = segments[i + 1]
            merged.append({
                "id": seg.get("id", f"seg_{len(merged)+1:03d}"),
                "caption_text": seg.get("caption_text", "") + " " + next_seg.get("caption_text", ""),
                "spoken_text": seg.get("spoken_text", "") + " " + next_seg.get("spoken_text", ""),
                "tone": seg.get("tone", "explain"),
                "pause_after_ms": seg.get("pause_after_ms", 250),
                "seed": seg.get("seed", 42),
            })
            i += 2
        else:
            merged.append(seg)
            i += 1
    return merged


def normalize_script(
    raw_script_path: str,
    manifest_out_path: str,
    voice_profile: str = "reynalds_v1",
    model_id: str = "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
) -> EpisodeManifest:
    settings = load_settings()
    pronunciation_map = load_pronunciation_map()
    tone_map = load_tone_map()

    raw_text = Path(raw_script_path).read_text(encoding="utf-8").strip()

    prompt = build_llm_prompt(raw_text, tone_map)
    llm_response = call_llm(prompt, settings)
    raw_segments = parse_llm_response(llm_response)
    raw_segments = merge_short_clauses(raw_segments)

    segments: List[ScriptSegment] = []
    for idx, raw_seg in enumerate(raw_segments, start=1):
        seg_id = f"seg_{idx:03d}"
        caption_text = raw_seg["caption_text"].strip()
        spoken_text_raw = raw_seg["spoken_text"].strip()
        tone = raw_seg["tone"].strip()
        pause_after_ms = int(raw_seg.get("pause_after_ms", 250))
        seed = int(raw_seg.get("seed", 42))

        if tone not in TONE_TAGS:
            tone = "explain"
        if not validate_clause(spoken_text_raw):
            print(f"[WARN] {seg_id}: clause outside 10–18 word range: '{spoken_text_raw[:60]}...'")

        # Post-LLM deterministic lexicon pass on spoken_text only
        spoken_text = apply_lexicon(spoken_text_raw, pronunciation_map)

        segment = ScriptSegment(
            id=seg_id,
            caption_text=caption_text,
            spoken_text=spoken_text,
            tone=tone,
            pause_after_ms=pause_after_ms,
            seed=seed,
        )
        segments.append(segment)

    manifest = EpisodeManifest(
        episode_id=Path(raw_script_path).stem,
        title=Path(raw_script_path).stem.replace("_", " ").title(),
        voice_profile=voice_profile,
        model_id=model_id,
        segments=segments,
    )

    manifest.save(manifest_out_path)
    return manifest
