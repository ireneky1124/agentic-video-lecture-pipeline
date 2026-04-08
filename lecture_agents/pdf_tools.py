"""Rasterize PDF slides to PNG images (one per page)."""

from __future__ import annotations

from pathlib import Path

import fitz

from lecture_agents.utils import ensure_dir, slide_png_basename


def rasterize_pdf_to_pngs(pdf_path: Path, out_dir: Path, dpi: int = 150) -> list[Path]:
    """Return ordered list of PNG paths slide_001.png, ..."""
    ensure_dir(out_dir)
    doc = fitz.open(pdf_path)
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    paths: list[Path] = []
    try:
        for i in range(doc.page_count):
            page = doc.load_page(i)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            name = slide_png_basename(i + 1)
            dest = out_dir / name
            pix.save(dest.as_posix())
            paths.append(dest)
    finally:
        doc.close()
    return paths
