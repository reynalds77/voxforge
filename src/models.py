"""Pydantic schemas and SHA-256 content hashing logic for VoxForge VO."""

from __future__ import annotations

import hashlib
from typing import List, Optional
from pydantic import BaseModel, Field


class ScriptSegment(BaseModel):
    id: str
    caption_text: str
    spoken_text: str
    tone: str
    pause_after_ms: int = 250
    seed: int = 42
    content_hash: Optional[str] = None

    def compute_hash(self, ref_wav_sha256: str, ref_text: str, model_id: str) -> str:
        raw = f"{self.spoken_text}|{self.tone}|{ref_wav_sha256}|{ref_text}|{model_id}|{self.seed}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class EpisodeManifest(BaseModel):
    episode_id: str
    title: str
    voice_profile: str
    model_id: str
    segments: List[ScriptSegment] = Field(default_factory=list)

    def save(self, path: str) -> None:
        import json
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(mode="json"), f, indent=2)

    @classmethod
    def load(cls, path: str) -> "EpisodeManifest":
        import json
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.model_validate(data)
