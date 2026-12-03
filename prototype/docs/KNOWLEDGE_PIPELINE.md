# Knowledge and document intelligence pipeline

Upload / JSON text → validate → store → `knowledge.processing_jobs` → extract/OCR adapter → chunk (800/120) → FTS always → embeddings if Ollama returns vectors → **Qdrant upsert** (not PostgreSQL pgvector) → retrieval searches Qdrant then re-checks PostgreSQL ACL → optional LLM or extractive answer with citations.

If `QDRANT_URL` is empty or Qdrant is down, indexing records `indexed_fts` and query falls back to PostgreSQL full-text search. That is not a simulated vector index.

Summarization is a separate stored artifact (`knowledge.document_summaries`). It is not a training job.

Statuses: queued, processing, indexed, indexed_fts, failed. Document approval is required before retrieval.

RAG indexing is **not** model training.
