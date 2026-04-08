"""Vision + prior-description chaining: one description per slide."""

from __future__ import annotations

from pathlib import Path

from lecture_agents.llm_client import LLMClient
from lecture_agents.schemas import SlideDescriptionBundle, SlideDescriptionItem
from lecture_agents.utils import write_json


def run_slide_description_agent(
    llm: LLMClient,
    pdf_path: Path,
    image_paths: list[Path],
    out_json: Path,
) -> SlideDescriptionBundle:
    system = (
        "You are an expert at reading presentation slides. For each request you see ONE slide image. "
        "Describe only what is needed to understand this slide in lecture context. "
        "Be factual: headings, bullets, diagrams, and how this slide relates to the thread so far. "
        "Reply with plain text only: a single coherent paragraph (no JSON)."
    )
    items: list[SlideDescriptionItem] = []
    prior_lines: list[str] = []

    for idx, img in enumerate(image_paths, start=1):
        chain = "\n".join(
            f"Slide {i}: {desc}" for i, desc in enumerate(prior_lines, start=1)
        )
        user_parts = []
        if chain:
            user_parts.append("Previous slide descriptions (in order):\n")
            user_parts.append(chain)
            user_parts.append(
                "\nNow describe ONLY the current slide (shown as image). "
                "Explicitly build on prior slides where relevant."
            )
        else:
            user_parts.append(
                "This is slide 1. Describe ONLY this slide (shown as image). "
                "Note title/topic and visible structure."
            )
        user_text = "\n".join(user_parts)
        desc = llm.complete(system=system, user_text=user_text, image_paths=[img])
        desc = " ".join(desc.split()).strip()
        items.append(
            SlideDescriptionItem(
                slide_index=idx,
                image_filename=img.name,
                description=desc,
            )
        )
        prior_lines.append(desc)

    bundle = SlideDescriptionBundle(
        source_pdf=pdf_path.name,
        slide_count=len(items),
        slides=items,
    )
    write_json(out_json, bundle)
    return bundle


def load_slide_descriptions(path: Path) -> SlideDescriptionBundle:
    from lecture_agents.utils import read_json

    data = read_json(path)
    return SlideDescriptionBundle.model_validate(data)
