import asyncio
import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from fastembed import TextEmbedding
from app.config import settings

_model: TextEmbedding | None = None

VECTOR_DIM = 384


def _get_model() -> TextEmbedding:
    global _model
    if _model is None:
        _model = TextEmbedding("BAAI/bge-small-en-v1.5")
    return _model


class VectorStore:
    def __init__(self):
        self.client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key or None,
        )

    def _embed(self, texts: list[str]) -> list[list[float]]:
        model = _get_model()
        return [v.tolist() for v in model.embed(texts)]

    def ensure_collection(self, collection_name: str):
        existing = [c.name for c in self.client.get_collections().collections]
        if collection_name not in existing:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=VECTOR_DIM, distance=Distance.COSINE),
            )

    async def upsert_texts(self, collection: str, texts: list[str], metadata: list[dict] = None) -> list[str]:
        self.ensure_collection(collection)
        vectors = await asyncio.to_thread(self._embed, texts)
        ids = [str(uuid.uuid4()) for _ in texts]
        points = [
            PointStruct(
                id=ids[i],
                vector=vectors[i],
                payload={**(metadata[i] if metadata else {}), "text": texts[i]},
            )
            for i in range(len(texts))
        ]
        self.client.upsert(collection_name=collection, points=points)
        return ids

    async def search(self, collection: str, query: str, limit: int = 5) -> list[str]:
        try:
            self.ensure_collection(collection)
            vector = await asyncio.to_thread(self._embed, [query])
            results = self.client.search(
                collection_name=collection,
                query_vector=vector[0],
                limit=limit,
            )
            return [r.payload.get("text", "") for r in results]
        except Exception:
            return []

    def delete_collection(self, collection: str):
        try:
            self.client.delete_collection(collection)
        except Exception:
            pass
