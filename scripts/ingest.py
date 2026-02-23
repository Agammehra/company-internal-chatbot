"""
scripts/ingest.py - Standalone script to ingest/re-index all documents
Usage: python scripts/ingest.py [--force]
"""
import sys
import os
import argparse
import logging

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Ingest company documents into the vector store.")
    parser.add_argument("--force", action="store_true", help="Force re-index (clears existing data)")
    args = parser.parse_args()

    from vector_store import ingest_documents

    logger.info("Starting document ingestion (force=%s)...", args.force)
    count = ingest_documents(force_reload=args.force)
    logger.info("✅ Done! %d chunks indexed.", count)


if __name__ == "__main__":
    main()
