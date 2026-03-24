"""
backend/services/rag/engine.py
RAG pipeline using sentence-transformers + ChromaDB — 100% local, free.
Falls back to built-in knowledge base if ChromaDB is empty.
"""
from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

from backend.core.config import get_settings
from backend.models.schemas import RAGResponse, SourceChunk
from backend.utils.ai_engine import answer_rag_question

logger    = logging.getLogger(__name__)
settings  = get_settings()

CHUNK_SIZE    = 400
CHUNK_OVERLAP = 80


def _chunk(text: str) -> list[str]:
    text   = re.sub(r"\n{3,}", "\n\n", text).strip()
    chunks, start = [], 0
    while start < len(text):
        end   = start + CHUNK_SIZE
        chunk = text[start:end]
        last  = max(chunk.rfind(". "), chunk.rfind("\n"))
        if last > CHUNK_SIZE // 2:
            end   = start + last + 1
            chunk = text[start:end]
        chunks.append(chunk.strip())
        start = end - CHUNK_OVERLAP
    return [c for c in chunks if len(c) > 30]


def _doc_id(filename: str, idx: int) -> str:
    return hashlib.md5(f"{filename}::{idx}".encode()).hexdigest()


class RAGEngine:
    def __init__(self) -> None:
        self._collection = None
        self._model      = None
        self._ready      = False
        self._try_init()

    def _try_init(self) -> None:
        """Try to load sentence-transformers + ChromaDB. Gracefully degrade if unavailable."""
        try:
            import chromadb
            from chromadb.config import Settings as CS
            from sentence_transformers import SentenceTransformer

            persist = Path(settings.chroma_persist_dir)
            persist.mkdir(parents=True, exist_ok=True)

            client = chromadb.PersistentClient(
                path=str(persist),
                settings=CS(anonymized_telemetry=False),
            )
            self._collection = client.get_or_create_collection(
                name=settings.chroma_collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            self._model = SentenceTransformer(settings.embedding_model)
            self._ready = True
            logger.info("RAG engine ready (ChromaDB + sentence-transformers)")
        except Exception as exc:
            logger.warning("RAG vector store unavailable (%s). Using knowledge base fallback.", exc)
            self._ready = False

    def ingest_docs(self) -> int:
        """Embed all markdown docs in data/docs/ into ChromaDB."""
        if not self._ready:
            return 0
        docs_dir = settings.docs_dir
        if not docs_dir.exists():
            return 0

        ids, embeddings, documents, metadatas = [], [], [], []
        for path in sorted(docs_dir.glob("*.md")) + sorted(docs_dir.glob("*.txt")):
            text   = path.read_text(encoding="utf-8")
            chunks = _chunk(text)
            for idx, chunk in enumerate(chunks):
                emb = self._model.encode(chunk, normalize_embeddings=True).tolist()
                ids.append(_doc_id(path.name, idx))
                embeddings.append(emb)
                documents.append(chunk)
                metadatas.append({"source": path.name, "chunk_index": idx})

        if ids:
            self._collection.upsert(ids=ids, embeddings=embeddings,
                                     documents=documents, metadatas=metadatas)
        return len(ids)

    def ask(self, question: str, top_k: int = 4) -> RAGResponse:
        """Answer question using vector search + fallback knowledge base."""
        context_chunks: list[str] = []
        source_chunks:  list[SourceChunk] = []

        if self._ready and self._collection and self._collection.count() > 0:
            try:
                q_emb   = self._model.encode(question, normalize_embeddings=True).tolist()
                results = self._collection.query(
                    query_embeddings=[q_emb], n_results=top_k,
                    include=["documents", "metadatas", "distances"],
                )
                for doc, meta, dist in zip(
                    results["documents"][0],
                    results["metadatas"][0],
                    results["distances"][0],
                ):
                    sim = round(1 - dist, 4)
                    context_chunks.append(doc)
                    source_chunks.append(SourceChunk(
                        document=meta["source"],
                        chunk_index=meta["chunk_index"],
                        content=doc[:300] + "…" if len(doc) > 300 else doc,
                        similarity_score=sim,
                    ))
            except Exception as exc:
                logger.warning("Vector search failed: %s", exc)

        answer = answer_rag_question(question, context_chunks)

        return RAGResponse(
            question=question,
            answer=answer,
            sources=source_chunks,
            context_used=len(source_chunks),
        )

    def list_docs(self) -> dict:
        if not self._ready or not self._collection:
            return {"total_chunks": 0, "documents": [], "status": "vector store unavailable — run: pip install sentence-transformers chromadb"}
        count = self._collection.count()
        sources: list[str] = []
        if count > 0:
            sample  = self._collection.get(limit=min(count, 100), include=["metadatas"])
            sources = sorted({m["source"] for m in sample["metadatas"]})
        return {
            "total_chunks": count,
            "documents": sources,
            "status": "ready" if count > 0 else "empty — run: make embed-docs",
        }


_rag: RAGEngine | None = None

def get_rag_engine() -> RAGEngine:
    global _rag
    if _rag is None:
        _rag = RAGEngine()
    return _rag
