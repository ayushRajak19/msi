from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from app.core.config import get_settings
from functools import lru_cache
from app.core.logging import get_logger

logger = get_logger("embedding_service")

@lru_cache()
def get_embedding_model() -> HuggingFaceEmbedding:
    settings = get_settings()
    logger.info(f"Initializing embedding model: {settings.EMBEDDING_MODEL}")
    # HuggingFaceEmbedding loads model through sentence-transformers under the hood
    return HuggingFaceEmbedding(model_name=settings.EMBEDDING_MODEL)
