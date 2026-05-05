"""Stage 1: ETL - Layout-aware PPTX extraction with Markdown output.

Skill 1.1: Extract slide hierarchy + Speaker Notes, convert to Markdown.
Speaker Notes often contain the richest lecture explanations.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def _shape_to_markdown(shape) -> str:
    """Convert a single PPTX shape to Markdown text."""
    parts: List[str] = []

    if shape.has_table:
        table = shape.table
        rows = list(table.rows)          # materialise to plain list — avoid slice bug
        if not rows:
            return ""
        headers = [c.text.strip() for c in rows[0].cells]
        parts.append("| " + " | ".join(headers) + " |")
        parts.append("| " + " | ".join(["---"] * len(headers)) + " |")
        for row in rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            parts.append("| " + " | ".join(cells) + " |")
        return "\n".join(parts)

    if shape.has_text_frame:
        for para in shape.text_frame.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            # Use indent level to decide bullet vs plain
            level = para.level
            if level == 0:
                parts.append(text)
            else:
                indent = "  " * (level - 1)
                parts.append(f"{indent}- {text}")

    return "\n".join(parts)


def _get_speaker_notes(slide) -> str:
    """Extract speaker notes text from a slide."""
    try:
        if slide.has_notes_slide:
            tf = slide.notes_slide.notes_text_frame
            notes = tf.text.strip()
            if notes:
                return notes
    except Exception:
        pass
    return ""


class PPTXExtractor:
    """Layout-aware PPTX extractor with Markdown output and Speaker Notes."""

    def extract_from_file(self, file_path: str) -> List[Dict[str, Any]]:
        from pptx import Presentation

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        prs = Presentation(str(path))
        documents: List[Dict[str, Any]] = []
        course_name = path.stem
        total_slides = len(prs.slides)

        for slide_idx, slide in enumerate(prs.slides, 1):
            sections: List[str] = []

            # --- Title ---
            title_text = ""
            if slide.shapes.title and slide.shapes.title.text.strip():
                title_text = slide.shapes.title.text.strip()
                sections.append(f"## {title_text}")

            # --- Body shapes (skip title) ---
            body_parts: List[str] = []
            for shape in slide.shapes:
                if shape == slide.shapes.title:
                    continue
                md = _shape_to_markdown(shape)
                if md.strip():
                    body_parts.append(md)

            if body_parts:
                sections.append("\n".join(body_parts))

            # --- Speaker Notes (Skill 1.1 key addition) ---
            notes = _get_speaker_notes(slide)
            if notes:
                sections.append(f"\n> **Ghi chú giảng viên:** {notes}")

            full_text = "\n\n".join(sections).strip()

            # Skip nearly-empty slides
            if len(full_text) < 20:
                continue

            documents.append({
                "text": full_text,
                "metadata": {
                    "source": str(path),
                    "course_name": course_name,
                    "slide_title": title_text,
                    "slide_number": slide_idx,
                    "total_slides": total_slides,
                    "file_name": path.name,
                    "has_notes": bool(notes),
                },
            })

        logger.info(
            f"Extracted {len(documents)} slides from {path.name} "
            f"({sum(1 for d in documents if d['metadata']['has_notes'])} with notes)"
        )
        return documents

    def extract_from_directory(self, directory: str) -> List[Dict[str, Any]]:
        dir_path = Path(directory)
        if not dir_path.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        all_docs: List[Dict[str, Any]] = []
        pptx_files = sorted(dir_path.glob("*.pptx")) + sorted(dir_path.glob("*.ppt"))

        for fp in pptx_files:
            try:
                docs = self.extract_from_file(str(fp))
                all_docs.extend(docs)
            except Exception as e:
                logger.error(f"Failed to process {fp.name}: {e}")

        notes_count = sum(1 for d in all_docs if d["metadata"]["has_notes"])
        logger.info(
            f"Total: {len(all_docs)} slides from {len(pptx_files)} files "
            f"({notes_count} slides with speaker notes)"
        )
        return all_docs
