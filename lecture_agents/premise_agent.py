"""Structured lecture premise from full slide_description.json."""

from __future__ import annotations

from pathlib import Path

from lecture_agents.llm_client import LLMClient
from lecture_agents.schemas import PremiseArtifact, SlideDescriptionBundle
from lecture_agents.utils import extract_json_object, write_json


def run_premise_agent(
    llm: LLMClient,
    bundle: SlideDescriptionBundle,
    out_json: Path,
) -> PremiseArtifact:
    lines = [f"Slide {s.slide_index}: {s.description}" for s in bundle.slides]
    body = "\n".join(lines)
    system = (
        "You design structured lecture premises from slide descriptions. "
        "Output a single JSON object only, no markdown."
    )
    user = f"""Slide descriptions for the full deck ({bundle.slide_count} slides):

{body}

Return JSON with:
- thesis (string)
- scope (string)
- audience (string)
- learning_objectives (array of strings)
- key_ideas (array of strings)
- assumptions (array of strings)
- related_context (string, optional context or empty string)
"""

    raw = llm.complete(system, user, image_paths=None)
    data = extract_json_object(raw)
    premise = PremiseArtifact.model_validate(data)
    write_json(out_json, premise)
    return premise
