"""ffmpeg: one segment per slide (PNG + MP3), then concatenate to final MP4."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from lecture_agents.utils import ensure_dir


def ffmpeg_executable() -> str:
    """Prefer system ffmpeg; fall back to imageio-ffmpeg binary when not on PATH."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg as iof

    return iof.get_ffmpeg_exe()


def _run_ffmpeg(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {' '.join(cmd)}\n{r.stderr or r.stdout}")


def make_slide_segment(png: Path, mp3: Path, out_mp4: Path) -> None:
    """Still image for exactly the audio duration; no long silent tail."""
    ensure_dir(out_mp4.parent)
    ff = ffmpeg_executable()
    cmd = [
        ff,
        "-y",
        "-loop",
        "1",
        "-i",
        png.as_posix(),
        "-i",
        mp3.as_posix(),
        "-vf",
        "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-c:v",
        "libx264",
        "-tune",
        "stillimage",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-pix_fmt",
        "yuv420p",
        out_mp4.as_posix(),
    ]
    _run_ffmpeg(cmd)


def concatenate_segments(segment_paths: list[Path], final_mp4: Path) -> None:
    if not segment_paths:
        raise ValueError("No segments to concatenate.")
    ensure_dir(final_mp4.parent)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        for p in segment_paths:
            safe = p.resolve().as_posix().replace("'", "'\\''")
            f.write(f"file '{safe}'\n")
        list_path = f.name
    try:
        ff = ffmpeg_executable()
        cmd = [
            ff,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            list_path,
            "-c",
            "copy",
            final_mp4.as_posix(),
        ]
        _run_ffmpeg(cmd)
    finally:
        Path(list_path).unlink(missing_ok=True)


def build_full_video(
    slide_images: list[Path],
    slide_audios: list[Path],
    segments_dir: Path,
    final_mp4: Path,
) -> None:
    if len(slide_images) != len(slide_audios):
        raise ValueError("slide_images and slide_audios length mismatch.")
    ensure_dir(segments_dir)
    segments: list[Path] = []
    for i, (img, aud) in enumerate(zip(slide_images, slide_audios, strict=True), start=1):
        seg = segments_dir / f"seg_{i:03d}.mp4"
        make_slide_segment(img, aud, seg)
        segments.append(seg)
    concatenate_segments(segments, final_mp4)
