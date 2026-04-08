"""Per-run project directory layout and timestamps."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from lecture_agents import config
from lecture_agents.utils import ensure_dir


def new_project_dir(output_root: Path | None = None) -> Path:
    root = config.default_projects_root(output_root)
    ensure_dir(root)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    proj = root / f"project_{stamp}"
    ensure_dir(proj)
    ensure_dir(proj / "slide_images")
    ensure_dir(proj / "audio")
    return proj.resolve()


def project_paths(project_dir: Path) -> dict[str, Path]:
    d = project_dir.resolve()
    return {
        "root": d,
        "slide_images": d / "slide_images",
        "audio": d / "audio",
        "premise": d / "premise.json",
        "arc": d / "arc.json",
        "slide_description": d / "slide_description.json",
        "slide_description_narration": d / "slide_description_narration.json",
    }
