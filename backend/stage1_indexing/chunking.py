"""Stage 1: Chunking - Slide-level first, split only if oversized.

Skill 2.1: For PPTX, each slide is the natural semantic boundary.
Using character-based splits across slide boundaries loses context.
"""

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

# A single slide rarely needs splitting, but cap at this to avoid
# overwhelming the embedding model's token limit (~512 tokens ≈ 1800 chars)
SLIDE_MAX_CHARS = 1800


class TextChunker:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 80, min_chunk_size: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    def _split_oversized(self, text: str) -> List[str]:
        """Only called when a single slide exceeds SLIDE_MAX_CHARS."""
        chunks: List[str] = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            if end < len(text):
                for sep in [".\n", ". ", "\n\n", "\n"]:
                    boundary = text.rfind(sep, start + self.chunk_size // 2, end)
                    if boundary != -1:
                        end = boundary + len(sep)
                        break
            chunk = text[start:end].strip()
            if len(chunk) >= self.min_chunk_size:
                chunks.append(chunk)
            next_start = end - self.chunk_overlap
            start = next_start if next_start > start else start + 1
        return chunks

    def chunk_documents(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        chunked: List[Dict[str, Any]] = []
        split_count = 0

        for doc in documents:
            text = doc["text"]
            meta = doc.get("metadata", {})

            if len(text) <= SLIDE_MAX_CHARS:
                # Skill 2.1: whole slide = 1 chunk
                chunked.append({
                    "text": text,
                    "metadata": {**meta, "chunk_index": 0, "total_chunks": 1},
                })
            else:
                # Oversized slide: split but keep slide context
                parts = self._split_oversized(text)
                split_count += 1
                for idx, part in enumerate(parts):
                    chunked.append({
                        "text": part,
                        "metadata": {**meta, "chunk_index": idx, "total_chunks": len(parts)},
                    })

        logger.info(
            f"Chunked {len(documents)} slides → {len(chunked)} chunks "
            f"({split_count} slides were split for being oversized)"
        )
        return chunked
