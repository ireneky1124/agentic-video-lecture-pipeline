"""Infer instructor speaking style from transcript; write style.json."""

from __future__ import annotations

from pathlib import Path

from lecture_agents.llm_client import LLMClient
from lecture_agents.schemas import StyleProfile
from lecture_agents.utils import extract_json_object, write_json


def run_style_agent(
    llm: LLMClient,
    transcript_path: Path,
    style_out: Path,
) -> StyleProfile:
    transcript = transcript_path.read_text(encoding="utf-8", errors="replace")
    system = (
        "You analyze lecture transcripts and caption files to infer the instructor's "
        "spoken delivery style. Output a single JSON object only, no markdown."
    )
    user = f"""Transcript/captions (may be noisy):

---
{transcript[:120000]}
---

Return JSON with these string fields (be specific, grounded in evidence from the text):
- tone
- pacing
- filler_usage
- transitions
- rhetorical_habits
- sentence_style
- audience_framing
- emphasis
- persona_note
- lexical_preferences

You may add extra keys if useful (they will be preserved)."""

    raw = llm.complete(system=system, user_text=user, image_paths=None)
    data = extract_json_object(raw)
    profile = StyleProfile.model_validate(data)
    write_json(style_out, profile)
    return profile
