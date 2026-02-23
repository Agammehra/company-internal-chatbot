"""
rag_pipeline.py - Retrieval Augmented Generation pipeline with source attribution
"""
import logging
from typing import Optional
import requests

from config import (
    LLM_PROVIDER,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    HUGGINGFACE_API_KEY,
    HUGGINGFACE_MODEL,
    ROLE_PERMISSIONS,
)
from vector_store import search

logger = logging.getLogger(__name__)

# ── System Prompt Template ─────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are a secure internal AI assistant for a fintech company.
You ONLY answer questions based on the provided company documents.
You are helpful, concise, and professional.
If the provided context does not contain enough information to answer the question,
say so clearly — do NOT fabricate information.
Always reference the source documents when possible."""

QUERY_TEMPLATE = """Context from company documents:
{context}

User Question: {query}

Please provide a helpful, accurate response based only on the context above.
Cite the source documents where relevant."""


def _build_context(chunks: list[dict]) -> str:
    """Format retrieved chunks into an LLM-ready context block."""
    parts = []
    for i, chunk in enumerate(chunks, 1):
        parts.append(
            f"[Source {i}: {chunk['source_file']} | Dept: {chunk['department']} | Relevance: {chunk['score']}]\n"
            f"{chunk['text']}"
        )
    return "\n\n---\n\n".join(parts)


# ── OpenAI LLM ─────────────────────────────────────────────────────────────────
def _call_openai(prompt: str, system: str) -> str:
    try:
        import openai
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1024,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error("OpenAI call failed: %s", e)
        raise RuntimeError(f"OpenAI error: {e}")


# ── HuggingFace Inference API ──────────────────────────────────────────────────
def _call_huggingface(prompt: str, system: str) -> str:
    full_prompt = f"{system}\n\n{prompt}"
    url = f"https://api-inference.huggingface.co/models/{HUGGINGFACE_MODEL}"
    headers = {"Authorization": f"Bearer {HUGGINGFACE_API_KEY}"}
    payload = {
        "inputs": full_prompt,
        "parameters": {"max_new_tokens": 512, "temperature": 0.3, "return_full_text": False},
    }
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, list) and data:
            return data[0].get("generated_text", "No response generated.").strip()
        return str(data)
    except Exception as e:
        logger.error("HuggingFace call failed: %s", e)
        raise RuntimeError(f"HuggingFace error: {e}")


# ── Mock LLM (demo / no API key) ───────────────────────────────────────────────
def _call_mock(prompt: str, chunks: list[dict]) -> str:
    if not chunks:
        return "I could not find any relevant information for your query in the documents you have access to."
    top = chunks[0]
    return (
        f"Based on the company documents, here is what I found:\n\n"
        f"{top['text'][:600]}...\n\n"
        f"*(Source: {top['source_file']}, Dept: {top['department']})*\n\n"
        f"*(Note: This is a demo response. Connect an LLM API for full AI-generated answers.)*"
    )


# ── Main RAG Function ──────────────────────────────────────────────────────────
def rag_query(query: str, role: str, n_results: int = 5) -> dict:
    """
    Full RAG pipeline:
      1. Retrieve role-filtered chunks from vector store
      2. Build augmented prompt
      3. Call LLM
      4. Return response with source attribution and confidence score
    """
    allowed_depts = ROLE_PERMISSIONS.get(role, ["general"])

    # Step 1: Retrieve
    chunks = search(query, role, n_results=n_results)

    if not chunks:
        return {
            "answer": (
                "I could not find any relevant information for your query. "
                f"As a '{role}' user, you have access to: {', '.join(allowed_depts)} documents."
            ),
            "sources": [],
            "confidence": 0.0,
            "chunks_retrieved": 0,
            "accessible_departments": allowed_depts,
        }

    # Step 2: Build prompt
    context = _build_context(chunks)
    prompt  = QUERY_TEMPLATE.format(context=context, query=query)

    # Step 3: Call LLM
    try:
        if LLM_PROVIDER == "openai" and OPENAI_API_KEY:
            answer = _call_openai(prompt, SYSTEM_PROMPT)
        elif LLM_PROVIDER == "huggingface" and HUGGINGFACE_API_KEY:
            answer = _call_huggingface(prompt, SYSTEM_PROMPT)
        else:
            answer = _call_mock(prompt, chunks)
    except RuntimeError as e:
        # Fallback to mock on API errors
        logger.warning("LLM call failed, falling back to mock: %s", e)
        answer = _call_mock(prompt, chunks)

    # Step 4: Build source citations
    sources = [
        {
            "file":       c["source_file"],
            "department": c["department"],
            "relevance":  c["score"],
            "snippet":    c["text"][:200] + "..." if len(c["text"]) > 200 else c["text"],
        }
        for c in chunks
    ]

    avg_confidence = round(sum(c["score"] for c in chunks) / len(chunks), 4)

    return {
        "answer":                 answer,
        "sources":                sources,
        "confidence":             avg_confidence,
        "chunks_retrieved":       len(chunks),
        "accessible_departments": allowed_depts,
    }
