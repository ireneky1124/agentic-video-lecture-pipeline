"""Per-slide narration with full context and prior-narration chaining."""

from __future__ import annotations

import json
from pathlib import Path

from lecture_agents.llm_client import LLMClient
from lecture_agents.schemas import (
    ArcArtifact,
    PremiseArtifact,
    SlideDescriptionBundle,
    SlideDescriptionNarrationBundle,
    SlideNarrationItem,
    StyleProfile,
)
from lecture_agents.utils import read_json, write_json


def run_narration_agent(
    llm: LLMClient,
    style: StyleProfile,
    premise: PremiseArtifact,
    arc: ArcArtifact,
    descriptions: SlideDescriptionBundle,
    image_paths: list[Path],
    out_json: Path,
    instructor_name: str = "your instructor",
) -> SlideDescriptionNarrationBundle:
    style_blob = json.dumps(style.model_dump(), indent=2)
    premise_blob = premise.model_dump_json(indent=2)
    arc_blob = arc.model_dump_json(indent=2)
    all_desc = json.dumps([s.model_dump() for s in descriptions.slides], indent=2)

    system = (
        "You write spoken lecture narration for a slide deck video. "
        "Narration should sound natural aloud, match the style profile, and follow the lecture arc. "
        "Do not read slide numbers. Do not mention 'this slide' repetitively. "
        "Reply with plain text only: the narration script for the current slide, no JSON."
    )

    prior_narrations: list[str] = []
    slides_out: list[SlideNarrationItem] = []

    for idx, (img, desc_item) in enumerate(zip(image_paths, descriptions.slides, strict=True), start=1):
        prior_block = "\n".join(
            f"Slide {i} prior narration:\n{n}\n" for i, n in enumerate(prior_narrations, start=1)
        )
        title_note = ""
        if idx == 1:
            title_note = (
                f"\nSPECIAL (slide 1 / title): The speaker must introduce themselves as {instructor_name} "
                "(adjust naturally if third-person is better) and give a short summary of the lecture topic "
                "and what listeners will take away. Keep it concise (under ~90 spoken seconds if possible).\n"
            )

        user = f"""Style profile (JSON):
{style_blob}

Premise (JSON):
{premise_blob}

Arc (JSON):
{arc_blob}

All slide descriptions (JSON, includes current slide):
{all_desc}

Current slide index: {idx}
Current slide description (focus):
{desc_item.description}
{title_note}
Prior narrations (do not repeat verbatim; maintain coherence):
{prior_block if prior_block else "(none — this is the first slide)"}

Write the narration script for slide {idx} only."""

        narration = llm.complete(system=system, user_text=user, image_paths=[img])
        narration = " ".join(narration.split()).strip()
        prior_narrations.append(narration)
        slides_out.append(
            SlideNarrationItem(
                slide_index=idx,
                image_filename=img.name,
                description=desc_item.description,
                narration=narration,
            )
        )

    bundle = SlideDescriptionNarrationBundle(
        source_pdf=descriptions.source_pdf,
        slide_count=len(slides_out),
        style_file="style.json",
        slides=slides_out,
    )
    write_json(out_json, bundle)
    return bundle


def load_style(path: Path) -> StyleProfile:
    data = read_json(path)
    return StyleProfile.model_validate(data)
