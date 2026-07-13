import os
from typing import List, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core.schema import TextNode
from app.core.config import get_settings
from app.core.exceptions import QdrantConnectionException
from app.core.logging import get_logger
from functools import lru_cache

logger = get_logger("qdrant_service")

@lru_cache()
def get_qdrant_client() -> QdrantClient:
    settings = get_settings()
    try:
        if settings.QDRANT_MODE == "local":
            path = settings.QDRANT_LOCAL_PATH
            logger.info(f"Initializing local QdrantClient at path: {path}")
            os.makedirs(path, exist_ok=True)
            return QdrantClient(path=path)
        else:
            logger.info(f"Initializing remote QdrantClient at url: {settings.QDRANT_URL}")
            return QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY
            )
    except Exception as e:
        logger.error(f"Failed to connect to Qdrant: {str(e)}")
        raise QdrantConnectionException(f"Failed to connect to Qdrant Vector Store: {str(e)}")

@lru_cache()
def get_vector_store() -> QdrantVectorStore:
    client = get_qdrant_client()
    settings = get_settings()
    
    # We must ensure the collection exists.
    # LlamaIndex's QdrantVectorStore can do it automatically if client is passed.
    # But it is safer to create it explicitly if not present to avoid similarity config mismatch.
    try:
        collections = client.get_collections().collections
        exists = any(c.name == settings.QDRANT_COLLECTION for c in collections)
        if not exists:
            logger.info(f"Creating collection {settings.QDRANT_COLLECTION}...")
            # sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 embedding dimension is 384
            client.create_collection(
                collection_name=settings.QDRANT_COLLECTION,
                vectors_config=models.VectorParams(
                    size=384,
                    distance=models.Distance.COSINE
                )
            )
            logger.info(f"Collection {settings.QDRANT_COLLECTION} created.")
    except Exception as e:
        logger.error(f"Error checking/creating collection: {str(e)}")
        # If Qdrant is mockable or offline during setup, raise QdrantConnectionException
        raise QdrantConnectionException(f"Qdrant collection access error: {str(e)}")
        
    return QdrantVectorStore(
        client=client,
        collection_name=settings.QDRANT_COLLECTION
    )

class QdrantService:
    def __init__(self):
        self.vector_store = get_vector_store()
        self.client = get_qdrant_client()
        self.settings = get_settings()

    def upsert_nodes(self, nodes: List[TextNode]) -> None:
        if not nodes:
            return
        logger.info(f"Upserting {len(nodes)} nodes to collection {self.settings.QDRANT_COLLECTION}")
        self.vector_store.add(nodes)

    def delete_by_source_id(self, source_id: str) -> None:
        logger.info(f"Deleting vectors for source_id: {source_id}")
        try:
            self.client.delete(
                collection_name=self.settings.QDRANT_COLLECTION,
                points_selector=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="source_id",
                            match=models.MatchValue(value=source_id)
                        )
                    ]
                )
            )
        except Exception as e:
            logger.error(f"Failed to delete points for source_id {source_id}: {str(e)}")

    def delete_by_session_id(self, session_id: str) -> None:
        logger.info(f"Deleting vectors for session_id: {session_id}")
        try:
            self.client.delete(
                collection_name=self.settings.QDRANT_COLLECTION,
                points_selector=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="session_id",
                            match=models.MatchValue(value=session_id)
                        )
                    ]
                )
            )
        except Exception as e:
            logger.error(f"Failed to delete points for session_id {session_id}: {str(e)}")

    def count_chunks_by_source_id(self, source_id: str) -> int:
        try:
            res = self.client.count(
                collection_name=self.settings.QDRANT_COLLECTION,
                count_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="source_id",
                            match=models.MatchValue(value=source_id)
                        )
                    ]
                )
            )
            return res.count
        except Exception as e:
            logger.error(f"Error counting chunks for source_id {source_id}: {str(e)}")
            return 0

    def get_source_preview(self, source_id: str) -> str:
        try:
            response = self.client.scroll(
                collection_name=self.settings.QDRANT_COLLECTION,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="source_id",
                            match=models.MatchValue(value=source_id)
                        )
                    ]
                ),
                limit=3,
                with_payload=True,
                with_vectors=False
            )
            points = response[0]
            if not points:
                return "No content indexed yet."
            # Sort points by chunk_index
            points.sort(key=lambda p: p.payload.get("metadata", {}).get("chunk_index", 0))
            
            texts = []
            for p in points:
                import json
                text = p.payload.get("text") or ""
                if not text:
                    node_content = p.payload.get("_node_content")
                    if node_content:
                        try:
                            node_dict = json.loads(node_content)
                            text = node_dict.get("text") or ""
                        except Exception:
                            pass
                if text:
                    texts.append(text)
                    
            combined = "\n\n".join(texts)
            return combined[:500]
        except Exception as e:
            logger.error(f"Error scrolling Qdrant for preview of {source_id}: {str(e)}")
            return "Failed to load content preview."


