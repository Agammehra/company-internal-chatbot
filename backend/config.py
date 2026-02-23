"""
config.py - Centralized configuration for the chatbot backend
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── JWT ────────────────────────────────────────────────────────────────────────
JWT_SECRET_KEY   = os.getenv("JWT_SECRET_KEY", "change-me-in-production-super-secret")
JWT_ALGORITHM    = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", 480))

# ── Database ───────────────────────────────────────────────────────────────────
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chatbot.db")

# ── Vector Store ───────────────────────────────────────────────────────────────
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")

# ── Embeddings ─────────────────────────────────────────────────────────────────
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CHUNK_SIZE      = 400
CHUNK_OVERLAP   = 60

# ── LLM ────────────────────────────────────────────────────────────────────────
LLM_PROVIDER       = os.getenv("LLM_PROVIDER", "openai")
OPENAI_API_KEY     = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL       = "gpt-3.5-turbo"
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", "")
HUGGINGFACE_MODEL  = os.getenv("HUGGINGFACE_MODEL", "mistralai/Mistral-7B-Instruct-v0.2")

# ── RBAC Role Definitions ──────────────────────────────────────────────────────
# Maps each role to a list of department tags it can access
ROLE_PERMISSIONS: dict[str, list[str]] = {
    "c_level":    ["finance", "marketing", "hr", "engineering", "general"],
    "finance":    ["finance", "general"],
    "marketing":  ["marketing", "general"],
    "hr":         ["hr", "general"],
    "engineering":["engineering", "general"],
    "employee":   ["general"],
}

ROLES = list(ROLE_PERMISSIONS.keys())

# ── Data Directory ─────────────────────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
