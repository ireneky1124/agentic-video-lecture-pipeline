"""Lecture arc from premise + slide descriptions."""

from __future__ import annotations

from pathlib import Path

from lecture_agents.llm_client import LLMClient
from lecture_agents.schemas import ArcArtifact, PremiseArtifact, SlideDescriptionBundle
from lecture_agents.utils import extract_json_object, write_json


def run_arc_agent(
    llm: LLMClient,
    premise: PremiseArtifact,
    descriptions: SlideDescriptionBundle,
    out_json: Path,
) -> ArcArtifact:
    desc_lines = [f"Slide {s.slide_index}: {s.description}" for s in descriptions.slides]
    premise_json = premise.model_dump_json(indent=2)
    desc_blob = "\n".join(desc_lines)

    system = (
        "You define a coherent lecture arc: flow, phases, and conceptual progression. "
        "Stay consistent with the premise and the slide content. "
        "Output a single JSON object only, no markdown."
    )
    user = f"""Premise:
{premise_json}

Slide descriptions:
{desc_blob}

Return JSON with:
- overview (string)
- phases (array of objects with name, slide_range like "1-3", goal, key_moves array of strings)
- conceptual_progression (array of strings, ordered narrative of ideas)
"""

    raw = llm.complete(system, user, image_paths=None)
    data = extract_json_object(raw)
    arc = ArcArtifact.model_validate(data)
    write_json(out_json, arc)
    return arc
