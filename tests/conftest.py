import pytest
from langgraph.checkpoint.memory import InMemorySaver
from rest_framework.test import APIClient

from agent import service
from agent.graph import build_graph
from knowledge_base import rag


@pytest.fixture(scope="session")
def chroma_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("chroma")


@pytest.fixture(autouse=True)
def offline(settings, monkeypatch, chroma_dir):
    """No network, no API key, throwaway vector store and checkpoints."""
    settings.LLM_PROVIDER = "mock"
    settings.EMBEDDING_BACKEND = "hash"
    settings.RAG_MAX_DISTANCE = 0.9
    settings.CHROMA_DIR = chroma_dir
    settings.API_TOKEN = ""
    rag.get_embeddings.cache_clear()
    if rag.chunk_count() == 0:
        rag.build_index()
    graph = build_graph(InMemorySaver())
    monkeypatch.setattr(service, "get_graph", lambda: graph)
    yield
    rag.get_embeddings.cache_clear()


@pytest.fixture
def client():
    return APIClient()
