"""Pydantic schemas for structured JSON artifacts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class StyleProfile(BaseModel):
    tone: str = ""
    pacing: str = ""
    filler_usage: str = ""
    transitions: str = ""
    rhetorical_habits: str = ""
    sentence_style: str = ""
    audience_framing: str = ""
    emphasis: str = ""
    persona_note: str = ""
    lexical_preferences: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)

    class Config:
        extra = "allow"


class SlideDescriptionItem(BaseModel):
    slide_index: int
    image_filename: str
    description: str


class SlideDescriptionBundle(BaseModel):
    source_pdf: str
    slide_count: int
    slides: list[SlideDescriptionItem]


class PremiseArtifact(BaseModel):
    thesis: str
    scope: str
    audience: str
    learning_objectives: list[str]
    key_ideas: list[str]
    assumptions: list[str]
    related_context: str = ""


class ArcPhase(BaseModel):
    name: str
    slide_range: str
    goal: str
    key_moves: list[str]


class ArcArtifact(BaseModel):
    overview: str
    phases: list[ArcPhase]
    conceptual_progression: list[str]


class SlideNarrationItem(BaseModel):
    slide_index: int
    image_filename: str
    description: str
    narration: str


class SlideDescriptionNarrationBundle(BaseModel):
    source_pdf: str
    slide_count: int
    style_file: str
    slides: list[SlideNarrationItem]
