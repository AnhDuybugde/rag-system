"""Stage 1: Indexing Pipeline - ETL → chunk → enrich → embed → store.

Skill 2.2: Context Enrichment.
The text stored in ChromaDB is the original Markdown slide content.
The text that gets EMBEDDED is enriched with metadata prefix so the
resulting vector carries the semantic context of course + slide title.

  embed_text = "Môn học: {course} | Slide {n}/{total}: {title}\n{content}"
  stored_text = original markdown content (for display in sources)
"""

import logging
from typing import Any, Dict, List

from stage1_indexing.chunking import TextChunker
from stage1_indexing.embedding import EmbeddingModel
from stage1_indexing.etl import PPTXExtractor
from stage1_indexing.vector_store import VectorStore

logger = logging.getLogger(__name__)


def _build_embed_text(text: str, metadata: Dict[str, Any]) -> str:
    """Prepend rich metadata prefix before embedding (Skill 2.2)."""
    course = metadata.get("course_name", "")
    slide_n = metadata.get("slide_number", "")
    total = metadata.get("total_slides", "")
    title = metadata.get("slide_title", "")
    fname = metadata.get("file_name", "")

    header_parts = []
    if fname:
        header_parts.append(f"File: {fname}")
    if course:
        header_parts.append(f"Môn học: {course}")
    if slide_n:
        slide_ref = f"Slide {slide_n}" + (f"/{total}" if total else "")
        if title:
            slide_ref += f": {title}"
        header_parts.append(slide_ref)

    header = " | ".join(header_parts)
    return f"{header}\n\n{text}" if header else text


class IndexingPipeline:
    def __init__(
        self,
        extractor: PPTXExtractor,
        chunker: TextChunker,
        embedder: EmbeddingModel,
        vector_store: VectorStore,
    ):
        self.extractor = extractor
        self.chunker = chunker
        self.embedder = embedder
        self.vector_store = vector_store

    def index_directory(self, directory: str) -> Dict[str, Any]:
        logger.info(f"Indexing directory: {directory}")

        docs = self.extractor.extract_from_directory(directory)
        if not docs:
            return {"error": "No documents found", "files_processed": 0}

        chunks = self.chunker.chunk_documents(docs)

        # Skill 2.2: enrich text for embedding, store original for display
        embed_texts = [_build_embed_text(c["text"], c["metadata"]) for c in chunks]
        stored_texts = [c["text"] for c in chunks]
        metadatas = [c["metadata"] for c in chunks]

        logger.info(f"Embedding {len(embed_texts)} enriched chunks...")
        embeddings = self.embedder.embed(embed_texts)

        self.vector_store.add_documents(stored_texts, embeddings, metadatas)

        files = {d["metadata"]["file_name"] for d in docs}
        notes_slides = sum(1 for d in docs if d["metadata"].get("has_notes"))
        return {
            "files_processed": len(files),
            "slides_extracted": len(docs),
            "slides_with_notes": notes_slides,
            "chunks_created": len(chunks),
            "vectors_stored": self.vector_store.count(),
        }

    def index_file(self, file_path: str) -> Dict[str, Any]:
        docs = self.extractor.extract_from_file(file_path)
        chunks = self.chunker.chunk_documents(docs)

        embed_texts = [_build_embed_text(c["text"], c["metadata"]) for c in chunks]
        stored_texts = [c["text"] for c in chunks]
        metadatas = [c["metadata"] for c in chunks]
        embeddings = self.embedder.embed(embed_texts)

        self.vector_store.add_documents(stored_texts, embeddings, metadatas)

        return {
            "slides_extracted": len(docs),
            "chunks_created": len(chunks),
            "vectors_stored": self.vector_store.count(),
        }
