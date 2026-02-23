"""
vector_store.py - Document ingestion, chunking, embedding, and semantic search with RBAC filtering
"""
import os
import re
import glob
import logging
from typing import Optional

import pandas as pd
import chromadb
from chromadb.utils import embedding_functions
try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    from langchain.text_splitter import RecursiveCharacterTextSplitter

from config import (
    CHROMA_PERSIST_DIR,
    EMBEDDING_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    ROLE_PERMISSIONS,
    DATA_DIR,
)

logger = logging.getLogger(__name__)

# ── ChromaDB Setup ─────────────────────────────────────────────────────────────
_client: Optional[chromadb.PersistentClient] = None
_collection = None
COLLECTION_NAME = "company_docs"


def _get_embedding_fn():
    return embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL
    )


def get_collection():
    """Lazily initialise and return the ChromaDB collection."""
    global _client, _collection
    if _collection is None:
        os.makedirs(CHROMA_PERSIST_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=_get_embedding_fn(),
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


# ── Text Cleaning ──────────────────────────────────────────────────────────────
def _clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\x00-\x7F]+", " ", text)
    return text.strip()


def _infer_department(file_path: str) -> str:
    """Derive department tag from folder structure."""
    parts = file_path.replace("\\", "/").split("/")
    for part in parts:
        if part in ("finance", "marketing", "hr", "engineering", "general"):
            return part
    return "general"


# ── Markdown Parser ────────────────────────────────────────────────────────────
def _parse_markdown(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ── CSV Parser ─────────────────────────────────────────────────────────────────
def _parse_csv(path: str) -> str:
    df = pd.read_csv(path)
    lines = [" | ".join(str(v) for v in row) for _, row in df.iterrows()]
    header = " | ".join(df.columns.tolist())
    return header + "\n" + "\n".join(lines)


# ── Ingest All Documents ───────────────────────────────────────────────────────
def ingest_documents(force_reload: bool = False) -> int:
    """
    Parse, chunk, tag, and index all company documents.
    Returns the number of chunks indexed.
    """
    collection = get_collection()

    if not force_reload and collection.count() > 0:
        logger.info("Vector store already populated (%d chunks). Skipping ingest.", collection.count())
        return collection.count()

    if force_reload:
        global _client, _collection
        _client.delete_collection(COLLECTION_NAME)
        _collection = _client.create_collection(
            name=COLLECTION_NAME,
            embedding_function=_get_embedding_fn(),
            metadata={"hnsw:space": "cosine"},
        )
        collection = _collection

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    docs, metadatas, ids = [], [], []
    chunk_idx = 0

    # Gather all .md and .csv files under DATA_DIR
    patterns = [
        os.path.join(DATA_DIR, "**", "*.md"),
        os.path.join(DATA_DIR, "**", "*.csv"),
    ]
    file_paths = []
    for pattern in patterns:
        file_paths.extend(glob.glob(pattern, recursive=True))

    for file_path in file_paths:
        department = _infer_department(file_path)
        file_name  = os.path.basename(file_path)

        try:
            if file_path.endswith(".csv"):
                raw_text = _parse_csv(file_path)
            else:
                raw_text = _parse_markdown(file_path)
        except Exception as e:
            logger.warning("Failed to parse %s: %s", file_path, e)
            continue

        raw_text = _clean_text(raw_text)
        chunks = splitter.split_text(raw_text)

        for chunk in chunks:
            if len(chunk.strip()) < 20:
                continue
            chunk_id = f"{department}_{file_name}_{chunk_idx}"
            docs.append(chunk)
            metadatas.append({
                "department": department,
                "source_file": file_name,
                "chunk_index": chunk_idx,
            })
            ids.append(chunk_id)
            chunk_idx += 1

        logger.info("Indexed %d chunks from %s (dept=%s)", len(chunks), file_name, department)

    # Batch upsert
    BATCH = 100
    for i in range(0, len(docs), BATCH):
        collection.upsert(
            documents=docs[i:i+BATCH],
            metadatas=metadatas[i:i+BATCH],
            ids=ids[i:i+BATCH],
        )

    logger.info("Ingestion complete: %d total chunks indexed.", chunk_idx)
    return chunk_idx


# ── Role-Filtered Semantic Search ─────────────────────────────────────────────
def search(query: str, role: str, n_results: int = 5) -> list[dict]:
    """
    Semantic search restricted to departments accessible by the given role.
    Returns a list of result dicts with keys: text, department, source_file, score.
    """
    allowed_depts = ROLE_PERMISSIONS.get(role, ["general"])
    collection = get_collection()

    if collection.count() == 0:
        ingest_documents()

    results = collection.query(
        query_texts=[query],
        n_results=min(n_results * 3, collection.count()),  # over-fetch then filter
        include=["documents", "metadatas", "distances"],
    )

    filtered = []
    docs      = results["documents"][0]
    metas     = results["metadatas"][0]
    distances = results["distances"][0]

    for doc, meta, dist in zip(docs, metas, distances):
        if meta.get("department") in allowed_depts:
            filtered.append({
                "text":        doc,
                "department":  meta.get("department"),
                "source_file": meta.get("source_file"),
                "score":       round(1 - dist, 4),   # cosine similarity
            })
        if len(filtered) >= n_results:
            break

    return filtered