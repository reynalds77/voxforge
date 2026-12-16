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

from models import EpisodeManifest, ScriptSegment

# Load .env file if present
load_dotenv()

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
    data = json.loads(text)
    return data["segments"]


def apply_lexicon(text: str, pronunciation_map: dict) -> str:
    """Deterministic regex/token replacement for technical jargon."""
    result = text
    # Sort by key length descending to avoid partial replacements
    for term in sorted(pronunciation_map.keys(), key=len, reverse=True):
        replacement = pronunciation_map[term]
        pattern = re.compile(re.escape(term), flags=re.IGNORECASE)
        result = pattern.sub(replacement, result)
    return result


def validate_clause(text: str, max_words: int = MAX_CLAUSE_WORDS) -> bool:
    words = [w for w in text.split() if w.strip()]
    return MIN_CLAUSE_WORDS <= len(words) <= max_words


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
            raise ValueError(
                f"Clause {seg_id} has invalid word count: '{spoken_text_raw}'"
            )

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
