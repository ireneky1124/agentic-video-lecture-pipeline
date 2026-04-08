#!/usr/bin/env python3
"""End-to-end agentic pipeline: PDF → slide images → structured JSON → TTS → ffmpeg MP4."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lecture_agents import config
from lecture_agents.arc_agent import run_arc_agent
from lecture_agents.audio_tools import get_tts_provider
from lecture_agents.llm_client import get_llm_client
from lecture_agents.narration_agent import load_style, run_narration_agent
from lecture_agents.pdf_tools import rasterize_pdf_to_pngs
from lecture_agents.premise_agent import run_premise_agent
from lecture_agents.project_manager import new_project_dir, project_paths
from lecture_agents.slide_description_agent import run_slide_description_agent
from lecture_agents.style_agent import run_style_agent
from lecture_agents.utils import slide_mp3_basename
from lecture_agents.video_tools import build_full_video


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Agentic lecture video pipeline (PDF → narrated MP4).")
    p.add_argument(
        "--pdf_path",
        type=Path,
        default=None,
        help="Path to lecture PDF. Defaults: repo root, then folder named "
        f"'{config.NAMED_INPUT_FOLDER}' on ancestor paths.",
    )
    p.add_argument(
        "--transcript_path",
        type=Path,
        default=None,
        help="Instructor transcript/captions for style.json. If omitted, existing repo style.json is used.",
    )
    p.add_argument(
        "--output_root",
        type=Path,
        default=None,
        help="Root directory for projects/ (default: <repo>/projects).",
    )
    p.add_argument(
        "--llm_provider",
        choices=["openai", "anthropic"],
        default="openai",
        help="LLM backend for agents (vision required).",
    )
    p.add_argument(
        "--tts_provider",
        choices=["openai", "gtts", "edge"],
        default="openai",
        help="Text-to-speech backend.",
    )
    p.add_argument(
        "--speaker_name",
        default="your instructor",
        help="Name used on slide 1 for self-introduction (narration agent).",
    )
    p.add_argument(
        "--dpi",
        type=int,
        default=150,
        help="Rasterization DPI for slide PNGs.",
    )
    return p.parse_args()


def resolve_pdf(cli_path: Path | None) -> Path:
    if cli_path is not None:
        resolved = cli_path.expanduser().resolve()
        if not resolved.is_file():
            sys.exit(f"PDF not found: {resolved}")
        return resolved
    found = config.find_default_pdf_path()
    if found is not None:
        return found
    repo = config.repo_root()
    sys.exit(
        f"Could not find {config.DEFAULT_PDF_BASENAME}. Place it under {repo} or pass --pdf_path."
    )


def main() -> None:
    args = parse_args()
    config.load_dotenv_if_present()
    pdf_path = resolve_pdf(args.pdf_path)
    style_path = config.default_style_json_path()

    if args.transcript_path is not None:
        tp = args.transcript_path.expanduser().resolve()
        if not tp.is_file():
            sys.exit(f"Transcript not found: {tp}")
        llm_style = get_llm_client(args.llm_provider)
        print(f"Building style profile from transcript → {style_path}")
        run_style_agent(llm_style, tp, style_path)
    else:
        if not style_path.is_file():
            sys.exit(
                f"No {style_path.name} found. Provide --transcript_path once to generate it, "
                "or add style.json to the repo root."
            )

    style = load_style(style_path)
    project_dir = new_project_dir(args.output_root)
    paths = project_paths(project_dir)
    print(f"Project directory: {project_dir}")

    print("Rasterizing PDF → PNGs...")
    images = rasterize_pdf_to_pngs(pdf_path, paths["slide_images"], dpi=args.dpi)

    llm = get_llm_client(args.llm_provider)
    print("Slide description agent (chained)...")
    desc_bundle = run_slide_description_agent(llm, pdf_path, images, paths["slide_description"])
    print("Premise agent...")
    premise = run_premise_agent(llm, desc_bundle, paths["premise"])
    print("Arc agent...")
    arc = run_arc_agent(llm, premise, desc_bundle, paths["arc"])
    print("Narration agent (chained, vision)...")
    narr_bundle = run_narration_agent(
        llm,
        style,
        premise,
        arc,
        desc_bundle,
        images,
        paths["slide_description_narration"],
        instructor_name=args.speaker_name,
    )

    tts = get_tts_provider(args.tts_provider)
    audio_paths: list[Path] = []
    print("TTS (per slide)...")
    for item in narr_bundle.slides:
        ap = paths["audio"] / slide_mp3_basename(item.slide_index)
        tts.synthesize(item.narration, ap)
        audio_paths.append(ap)

    final_name = f"{pdf_path.stem}.mp4"
    final_video = project_dir / final_name
    segments_dir = project_dir / "_segments"
    print("ffmpeg: segments + final concat...")
    build_full_video(images, audio_paths, segments_dir, final_video)
    print(f"Done. Final video: {final_video}")


if __name__ == "__main__":
    main()
