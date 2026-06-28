"""Build calibrated synthetic PDF attachments for the CAG stress test.

Generates ``attach_5kb.pdf``, ``attach_20kb.pdf``, ``attach_50kb.pdf`` and
``attach_100kb.pdf`` under this directory. ``0 KB`` is the baseline with no
attachment — no file is produced for that size.

The PDFs are deterministic (fixed Lorem seed text) and git-ignored; the runner
regenerates them before a stress pass if missing.

Usage::

    uv sync --dev
    uv run python -m evals.stress.fixtures.build_pdfs
    uv run python -m evals.stress.fixtures.build_pdfs --output /tmp/fixtures
"""

from __future__ import annotations

import argparse
from pathlib import Path

from fpdf import FPDF

# Fixed paragraph — repeating it keeps output deterministic across runs.
_LOREM_PARAGRAPH = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, "
    "quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo "
    "consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse "
    "cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat "
    "non proident, sunt in culpa qui officia deserunt mollit anim id est laborum."
)

TARGET_SIZES_KB: tuple[int, ...] = (5, 20, 50, 100)

_DEFAULT_DIR = Path(__file__).resolve().parent


def pdf_filename(size_kb: int) -> str:
    return f"attach_{size_kb}kb.pdf"


def pdf_path(size_kb: int, output_dir: Path | None = None) -> Path:
    """Resolved path for a calibrated fixture (may not exist yet)."""
    base = output_dir if output_dir is not None else _DEFAULT_DIR
    return base / pdf_filename(size_kb)


def _render_pdf_bytes(*, paragraphs: int) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)

    for i in range(paragraphs):
        pdf.multi_cell(0, 5, _LOREM_PARAGRAPH)
        pdf.ln(3)
        if i % 12 == 11:
            pdf.add_page()

    # fpdf2 returns ``bytearray`` when called with no path argument.
    return bytes(pdf.output())


def build_pdf_bytes(*, target_kb: int) -> bytes:
    """Return PDF bytes whose on-disk size is at least ``target_kb`` KiB."""
    target_bytes = target_kb * 1024
    paragraphs = max(1, target_kb * 2)

    while True:
        data = _render_pdf_bytes(paragraphs=paragraphs)
        if len(data) >= target_bytes:
            return data
        # Scale up paragraph count from the last render ratio.
        ratio = target_bytes / max(len(data), 1)
        paragraphs = max(paragraphs + 1, int(paragraphs * ratio * 1.05))


def build_all(output_dir: Path | None = None) -> list[Path]:
    """Write all calibrated PDFs; return the paths created."""
    base = output_dir if output_dir is not None else _DEFAULT_DIR
    base.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    for size_kb in TARGET_SIZES_KB:
        data = build_pdf_bytes(target_kb=size_kb)
        path = pdf_path(size_kb, base)
        path.write_bytes(data)
        written.append(path)
        print(f"Wrote {path.name}: {len(data) // 1024} KiB ({len(data)} bytes)")
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=_DEFAULT_DIR,
        help="Directory for attach_*.pdf (default: this package directory)",
    )
    args = parser.parse_args()
    build_all(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
