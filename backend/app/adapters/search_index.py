"""The search index in Qdrant. It can be built again from the chunks in PostgreSQL."""

from collections.abc import Sequence

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ApiException

from app.adapters.database import Chunk
from app.adapters.openai_embeddings import DIMENSIONS, MODEL
from app.core.config import settings

COLLECTION = MODEL  # vectors of different models cannot be compared
CANDIDATES = 20  # from each of the two searches

# Everything that Qdrant raises when it is down or refuses a request.
SearchIndexError = ApiException

client = QdrantClient(
    url=settings.qdrant_url,
    api_key=settings.qdrant_api_key.get_secret_value() or None,
    timeout=30,
    check_compatibility=False,  # this would need Qdrant when Athena starts
)


def prepare() -> None:
    """Create the collection before the first document."""
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=models.VectorParams(size=DIMENSIONS, distance=models.Distance.COSINE),
        )
    # Not only for a new collection: Athena can stop between these steps. An existing index stays.
    text = models.TextIndexParams(
        type=models.TextIndexType.TEXT,
        tokenizer=models.TokenizerType.CODE,  # finds "select_related" and "HTTPServer" by their parts
        scoring=True,  # BM25
    )
    number = models.PayloadSchemaType.INTEGER
    client.create_payload_index(COLLECTION, "text", text, wait=True)
    for field in ("user_id", "document_id", "section_id"):
        client.create_payload_index(COLLECTION, field, number, wait=True)


def save(user_id: int, chunks: Sequence[Chunk], vectors: list[list[float]]) -> None:
    client.upsert(
        COLLECTION,
        [
            models.PointStruct(
                id=chunk.id,
                vector=vector,
                payload={
                    "user_id": user_id,
                    "document_id": chunk.document_id,
                    "section_id": chunk.section_id,
                    "text": chunk.text,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ],
        wait=True,
    )


def delete(document_id: int) -> None:
    """Delete the points of a document. A document without points is not an error."""
    if client.collection_exists(COLLECTION):
        client.delete(COLLECTION, _where(document_id=document_id), wait=True)


def find(vector: list[float], words: str, **fields: int) -> list[int]:
    """Return the IDs of the best chunks, by meaning and by exact words. Best first.

    The fields limit the search, for example to one user_id.
    """
    if not client.collection_exists(COLLECTION):
        return []
    # Both searches need the filter, or the chunks of other users fill the candidates.
    only = _where(**fields)
    found = client.query_points(
        COLLECTION,
        prefetch=[
            models.Prefetch(query=vector, filter=only, limit=CANDIDATES),
            models.Prefetch(
                query=models.TextQuery(text=words), using="text", filter=only, limit=CANDIDATES
            ),
        ],
        query=models.RrfQuery(rrf=models.Rrf()),
        limit=2 * CANDIDATES,
        with_payload=False,
    )
    return [point.id for point in found.points]


def _where(**fields: int) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(key=field, match=models.MatchValue(value=value))
            for field, value in fields.items()
        ]
    )
