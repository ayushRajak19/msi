import pytest
from llama_index.core.schema import TextNode
from app.retrieval.source_aware_retriever import SourceAwareRetriever
from app.services.qdrant_service import QdrantService
from app.retrieval.query_engine import get_vector_index

def test_session_isolation_and_source_aware_merge(mock_qdrant, mock_embeddings):
    # Set the mocks to return the same vector so cosine similarity is exactly 1.0
    mock_embeddings.vector = [0.1] * 384


    node_w_a = TextNode(
        text="Whalexy navigation guide content",
        metadata={
            "source_id": "src-w-a",
            "session_id": "session-a",
            "scope": "testing",
            "source_family": "whalexy",
            "title": "Whalexy Nav",
            "page_number": 5
        }
    )
    node_m_a = TextNode(
        text="Meta setup instructions for WhatsApp Cloud API",
        metadata={
            "source_id": "src-m-a",
            "session_id": "session-a",
            "scope": "testing",
            "source_family": "meta",
            "title": "Meta Cloud API",
            "section_title": "Setup"
        }
    )
    node_w_b = TextNode(
        text="Whalexy other content for session B",
        metadata={
            "source_id": "src-w-b",
            "session_id": "session-b",
            "scope": "testing",
            "source_family": "whalexy",
            "title": "Whalexy B Nav"
        }
    )

    node_w_a.embedding = [0.1] * 384
    node_m_a.embedding = [0.1] * 384
    node_w_b.embedding = [0.1] * 384

    q_service = QdrantService()
    q_service.upsert_nodes([node_w_a, node_m_a, node_w_b])

    # Build VectorIndex
    index = get_vector_index()
    retriever = SourceAwareRetriever(index)

    # Retrieve for Session A
    results = retriever.retrieve("navigation", "session-a", "testing")

    # Verify session isolation
    assert len(results) == 2
    for r in results:
        assert r.node.metadata["session_id"] == "session-a"

    # Verify both Whalexy and Meta results are returned
    families = {r.node.metadata["source_family"] for r in results}
    assert "whalexy" in families
    assert "meta" in families

    # Retrieve for Session B
    results_b = retriever.retrieve("navigation", "session-b", "testing")
    assert len(results_b) == 1
    assert results_b[0].node.metadata["session_id"] == "session-b"
