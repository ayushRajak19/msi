import pytest
import os
from pathlib import Path
from unittest.mock import MagicMock, patch
from qdrant_client import QdrantClient
from qdrant_client.http import models
from llama_index.core.embeddings import BaseEmbedding
from typing import List

# Force test environment variables before any app imports
os.environ["APP_ENV"] = "testing"
os.environ["INTERNAL_API_KEY"] = "test-secret-key"
os.environ["GROQ_API_KEY"] = "gsk_testgroqkey123"
os.environ["GROQ_MODEL"] = "llama-3.1-8b-instant"
os.environ["SQLITE_DATABASE_PATH"] = "./data/test_whalexy_ai.db"
os.environ["QDRANT_MODE"] = "local"
os.environ["QDRANT_LOCAL_PATH"] = "./data/test_qdrant"

from app.repositories.database import init_db

class DummyEmbedding(BaseEmbedding):
    vector: List[float] = [0.1] * 384

    def __init__(self):
        super().__init__(model_name="dummy", callback_manager=None)
        
    def _get_query_embedding(self, query: str):
        return self.vector
        
    def _get_text_embedding(self, text: str):
        return self.vector
        
    def _get_text_embeddings(self, texts: List[str]):
        return [self.vector] * len(texts)

    async def _aget_query_embedding(self, query: str):
        return self._get_query_embedding(query)

    async def _aget_text_embedding(self, text: str):
        return self._get_text_embedding(text)

@pytest.fixture(autouse=True)
def setup_db():
    db_path = Path("./data/test_whalexy_ai.db")
    if db_path.exists():
        try:
            db_path.unlink()
        except Exception:
            pass
            
    for wal in ["./data/test_whalexy_ai.db-wal", "./data/test_whalexy_ai.db-shm"]:
        p = Path(wal)
        if p.exists():
            try:
                p.unlink()
            except Exception:
                pass
                
    init_db()
    yield
    
    db_path = Path("./data/test_whalexy_ai.db")
    if db_path.exists():
        try:
            db_path.unlink()
        except Exception:
            pass

@pytest.fixture(autouse=True)
def mock_qdrant():
    client = QdrantClient(":memory:")
    client.create_collection(
        collection_name="whalexy_unified_knowledge",
        vectors_config=models.VectorParams(
            size=384,
            distance=models.Distance.COSINE
        )
    )
    with patch("app.services.qdrant_service.get_qdrant_client", return_value=client):
        from llama_index.vector_stores.qdrant import QdrantVectorStore
        store = QdrantVectorStore(client=client, collection_name="whalexy_unified_knowledge")
        with patch("app.services.qdrant_service.get_vector_store", return_value=store):
            yield client

@pytest.fixture(autouse=True)
def mock_embeddings():
    embed = DummyEmbedding()
    with patch("app.services.embedding_service.get_embedding_model", return_value=embed):
        yield embed

@pytest.fixture
def mock_groq():
    mock_llm = MagicMock()
    mock_chat_response = MagicMock()
    mock_chat_response.message.content = "Mocked answer from Groq."
    mock_llm.chat.return_value = mock_chat_response
    
    with patch("app.services.groq_service.get_groq_llm", return_value=mock_llm):
        yield mock_llm

from app.services.qdrant_service import get_vector_store, get_qdrant_client
from app.services.embedding_service import get_embedding_model
from app.core.config import get_settings

@pytest.fixture(autouse=True)
def clear_caches():
    get_vector_store.cache_clear()
    get_qdrant_client.cache_clear()
    get_embedding_model.cache_clear()
    get_settings.cache_clear()
    yield
    get_vector_store.cache_clear()
    get_qdrant_client.cache_clear()
    get_embedding_model.cache_clear()
    get_settings.cache_clear()

