"""Paths, defaults, and environment-backed settings."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_PDF_BASENAME = "Lecture_17_AI_screenplays.pdf"
NAMED_INPUT_FOLDER = "GenAI - hw7 - Agentic Video Lecture Pipeline"


def repo_root() -> Path:
    """Directory containing run_lecture_pipeline.py and lecture_agents/."""
    return Path(__file__).resolve().parent.parent


def find_default_pdf_path() -> Path | None:
    """Resolve PDF: repo root first, then folder named NAMED_INPUT_FOLDER on ancestor path."""
    root = repo_root()
    primary = root / DEFAULT_PDF_BASENAME
    if primary.is_file():
        return primary.resolve()
    for base in [root, *root.parents]:
        nested = base / NAMED_INPUT_FOLDER / DEFAULT_PDF_BASENAME
        if nested.is_file():
            return nested.resolve()
    return None


def default_style_json_path() -> Path:
    return repo_root() / "style.json"


def default_projects_root(output_root: Path | None) -> Path:
    if output_root is not None:
        return output_root
    return repo_root() / "projects"


def load_dotenv_if_present() -> None:
    try:
        from dotenv import load_dotenv

        env_path = repo_root() / ".env"
        if env_path.is_file():
            load_dotenv(env_path)
    except ImportError:
        pass


def openai_api_key() -> str | None:
    return os.environ.get("OPENAI_API_KEY")


def anthropic_api_key() -> str | None:
    return os.environ.get("ANTHROPIC_API_KEY")
