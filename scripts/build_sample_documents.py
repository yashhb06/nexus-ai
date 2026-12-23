"""Render knowledge_base/_source/*.md to the PDF and DOCX files the ingestion pipeline reads.

Only needed after editing a source file. Requires backend/requirements-dev.txt.
"""

import re
from pathlib import Path
from typing import Any

import _paths
import yaml
from docx import Document
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

KB = _paths.ROOT / "knowledge_base"
DOCX_SOURCES = {"employee_benefits_policy", "workplace_conduct_policy"}


def parse(path: Path) -> tuple[dict[str, Any], str, list[tuple[str, str]]]:
    _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    notice, *sections = re.split(r"^## ", body, flags=re.M)
    pairs = [tuple(part.strip() for part in s.split("\n", 1)) for s in sections]
    return yaml.safe_load(front), notice.strip().lstrip("> "), pairs  # type: ignore[return-value]


def metadata_string(meta: dict[str, Any]) -> str:
    keys = ("department", "category", "version", "effective_date")
    return "; ".join(f"{key}={meta[key]}" for key in keys)


def build_pdf(target: Path, meta: dict[str, Any], notice: str, sections: list) -> None:
    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph(meta["title"], styles["Title"]),
        Paragraph(notice, styles["Italic"]),
        Spacer(1, 12),
    ]
    for heading, text in sections:
        story += [Paragraph(heading, styles["Heading2"]), Paragraph(text, styles["BodyText"])]

    def footer(canvas: Any, doc: Any) -> None:
        canvas.setFont("Helvetica", 8)
        canvas.drawCentredString(A5[0] / 2, 24, f"Page {doc.page}")

    SimpleDocTemplate(
        str(target),
        pagesize=A5,
        title=meta["title"],
        author="Nexus Demo Corp (fictional)",
        keywords=metadata_string(meta),
        invariant=True,
    ).build(story, onFirstPage=footer, onLaterPages=footer)


def build_docx(target: Path, meta: dict[str, Any], notice: str, sections: list) -> None:
    document = Document()
    document.core_properties.title = meta["title"]
    document.core_properties.keywords = metadata_string(meta)
    document.core_properties.author = "Nexus Demo Corp (fictional)"
    document.add_heading(meta["title"], 0)
    document.add_paragraph(notice)
    for heading, text in sections:
        document.add_heading(heading, 2)
        document.add_paragraph(text)
    document.save(str(target))


def main() -> None:
    for source in sorted((KB / "_source").glob("*.md")):
        meta, notice, sections = parse(source)
        folder = KB / meta["department"].lower()
        is_docx = source.stem in DOCX_SOURCES
        target = folder / f"{source.stem}{'.docx' if is_docx else '.pdf'}"
        (build_docx if is_docx else build_pdf)(target, meta, notice, sections)
        print(target.relative_to(_paths.ROOT))


if __name__ == "__main__":
    main()
