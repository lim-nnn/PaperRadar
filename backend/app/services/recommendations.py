from functools import lru_cache
from hashlib import sha256
from threading import Lock

from app.core.config import BGE_MODEL
from app.db.database import DATA_DIR

_model_lock = Lock()


@lru_cache(maxsize=1)
def semantic_engine():
    import chromadb
    from sentence_transformers import SentenceTransformer

    client = chromadb.PersistentClient(path=str(DATA_DIR / "chroma"))
    model_key = sha256(BGE_MODEL.encode()).hexdigest()[:12]
    collection = client.get_or_create_collection(
        name=f"papers-{model_key}", metadata={"hnsw:space": "cosine"}, embedding_function=None
    )
    model = SentenceTransformer(BGE_MODEL, device="cpu")
    model.max_seq_length = min(model.max_seq_length or 512, 512)
    return model, collection


def semantic_rank(papers, terms, limit):
    documents = ["\n".join([paper["title"], paper.get("abstract", "")[:2800]]) for paper in papers]
    keys = [sha256(document.encode()).hexdigest() for document in documents]
    unique = dict(zip(keys, documents))
    with _model_lock:
        model, collection = semantic_engine()
        existing = set(collection.get(ids=list(unique), include=[])["ids"])
        missing = [key for key in unique if key not in existing]
        if missing:
            vectors = model.encode([unique[key] for key in missing], normalize_embeddings=True)
            collection.upsert(ids=missing, embeddings=vectors.tolist())
        embedding = model.encode(["；".join(terms)], normalize_embeddings=True)
        result = collection.query(query_embeddings=embedding.tolist(), ids=list(unique),
                                  n_results=min(limit, len(unique)), include=["distances"])
    by_key = dict(zip(keys, papers))
    return [{**by_key[key], "similarity": round(1 - distance, 4)}
            for key, distance in zip(result["ids"][0], result["distances"][0])]
