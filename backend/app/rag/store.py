"""Qdrant vector store: ingest the knowledge base and search it."""

import logging
import warnings
from dataclasses import dataclass

from qdrant_client import QdrantClient, models

from app.config import Settings
from app.llm.base import CounselorModel
from app.rag.chunking import Chunk, load_knowledge

log = logging.getLogger(__name__)


@dataclass
class Hit:
    title: str
    text: str
    file: str
    source: str
    country: str
    score: float


def build_client(settings: Settings) -> QdrantClient:
    if settings.qdrant_url == "memory":
        return QdrantClient(":memory:")
    return QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)


class KnowledgeStore:
    def __init__(self, client: QdrantClient, model: CounselorModel, collection: str):
        self.client = client
        self.model = model
        # Different embedding models produce different vector sizes, so the
        # collection name carries the dimension. Switching providers then never
        # collides with an old collection.
        self.collection = f"{collection}_{model.embedding_dim}"

    def is_empty(self) -> bool:
        if not self.client.collection_exists(self.collection):
            return True
        return self.client.count(self.collection).count == 0

    def ingest(self, chunks: list[Chunk], recreate: bool = False) -> int:
        if recreate and self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(
                    size=self.model.embedding_dim, distance=models.Distance.COSINE
                ),
            )
            # Index the field we filter on so filtered search stays fast at scale.
            # (In-memory Qdrant ignores indexes and warns; that is fine for a demo.)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                self.client.create_payload_index(
                    self.collection, "country", field_schema=models.PayloadSchemaType.KEYWORD
                )
        if not chunks:
            return 0

        vectors = self.model.embed([c.text for c in chunks])
        points = [
            models.PointStruct(
                id=chunk.id,
                vector=vector,
                payload={
                    "title": chunk.title,
                    "text": chunk.text,
                    "file": chunk.file,
                    **chunk.metadata,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        self.client.upsert(self.collection, points=points)
        log.info("Ingested %d chunks into %s", len(points), self.collection)
        return len(points)

    def ingest_directory(self, settings: Settings, recreate: bool = False) -> int:
        return self.ingest(load_knowledge(settings.knowledge_dir), recreate=recreate)

    def search(self, query: str, countries: list[str] | None = None, limit: int = 5) -> list[Hit]:
        query_filter = None
        if countries:
            # Always keep "general" chunks (tests, documents, timelines) in play.
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="country", match=models.MatchAny(any=[*countries, "general"])
                    )
                ]
            )
        vector = self.model.embed([query])[0]
        result = self.client.query_points(
            self.collection,
            query=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        return [
            Hit(
                title=p.payload["title"],
                text=p.payload["text"],
                file=p.payload["file"],
                source=p.payload.get("source", ""),
                country=p.payload.get("country", "general"),
                score=p.score,
            )
            for p in result.points
        ]
