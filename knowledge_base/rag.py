"""Load -> split -> embed -> store in ChromaDB -> retrieve."""
import hashlib
import math
import re
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings
from django.conf import settings
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

DOCS_DIR = Path(__file__).parent / "documents"


class HashEmbeddings(Embeddings):
    """Offline bag-of-words stand-in for tests. Not semantic."""

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * 512
        for word in re.findall(r"[a-z0-9]{3,}", text.lower()):
            vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % 512] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]


class LocalEmbeddings(Embeddings):
    """sentence-transformers model running on this machine."""

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # heavy import

        self.model = SentenceTransformer(model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:
    if settings.EMBEDDING_BACKEND == "hash":
        return HashEmbeddings()
    if settings.EMBEDDING_BACKEND == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=settings.GEMINI_EMBEDDING_MODEL, google_api_key=settings.GOOGLE_API_KEY)
    return LocalEmbeddings(settings.EMBEDDING_MODEL)


def _client():
    return chromadb.PersistentClient(
        path=str(settings.CHROMA_DIR), settings=ChromaSettings(anonymized_telemetry=False))


def _name() -> str:
    return f"opspilot_{settings.EMBEDDING_BACKEND}"


def _collection():
    return _client().get_or_create_collection(_name(), metadata={"hnsw:space": "cosine"})


def chunk_count() -> int:
    return _collection().count()


def build_index() -> int:
    splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=100)
    ids, texts, metadatas = [], [], []
    for path in sorted(DOCS_DIR.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        title = content.splitlines()[0].lstrip("# ")
        for i, chunk in enumerate(splitter.split_text(content)):
            ids.append(f"{path.name}:{i}")
            texts.append(f"{title}\n{chunk}")
            metadatas.append({"source": path.name, "title": title})
    embeddings = get_embeddings().embed_documents(texts)
    if _name() in [c.name for c in _client().list_collections()]:
        _client().delete_collection(_name())
    _collection().add(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)
    return len(ids)


def search(query: str) -> list[dict]:
    """Return relevant chunks only; an empty list means nothing was close enough."""
    collection = _collection()
    if collection.count() == 0:
        raise RuntimeError("Knowledge base is empty. Run: python manage.py index_knowledge_base")
    found = collection.query(
        query_embeddings=[get_embeddings().embed_query(query)], n_results=settings.RAG_TOP_K)
    return [
        {"source": meta["source"], "title": meta["title"], "content": doc, "distance": round(dist, 3)}
        for doc, meta, dist in zip(found["documents"][0], found["metadatas"][0], found["distances"][0])
        if dist <= settings.RAG_MAX_DISTANCE
    ]
