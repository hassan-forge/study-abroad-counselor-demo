"""Load the markdown knowledge base into Qdrant.

python -m app.rag.ingest            # add or update chunks
python -m app.rag.ingest --recreate # drop the collection and rebuild it
"""

import argparse
import logging

from app.config import get_settings
from app.llm import build_model
from app.rag.chunking import load_knowledge
from app.rag.store import KnowledgeStore, build_client


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recreate", action="store_true", help="rebuild the collection")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    if settings.qdrant_url == "memory":
        raise SystemExit("QDRANT_URL is 'memory'; point it at a Qdrant server to ingest.")

    chunks = load_knowledge(settings.knowledge_dir)
    store = KnowledgeStore(
        build_client(settings), build_model(settings), settings.qdrant_collection
    )
    count = store.ingest(chunks, recreate=args.recreate)
    files = len({c.file for c in chunks})
    print(f"Ingested {count} chunks from {files} files into {store.collection}")


if __name__ == "__main__":
    main()
