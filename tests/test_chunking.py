from llama_index.core import Document
from app.ingestion.chunker import chunk_documents

def test_chunking_metadata_preservation():
    doc = Document(
        text="This is a long piece of text that will be split. " * 30,
        metadata={
            "source_id": "test-src-uuid",
            "source_family": "whalexy",
            "source_type": "pdf",
            "title": "Test PDF Guide",
            "category": "nav_guide",
            "language": "en",
            "page_number": 12,
            "session_id": "test-session-uuid",
            "scope": "testing",
            "content_hash": "hash12345"
        }
    )
    
    nodes = chunk_documents([doc])
    assert len(nodes) > 0
    for i, node in enumerate(nodes):
        meta = node.metadata
        assert meta["source_id"] == "test-src-uuid"
        assert meta["source_family"] == "whalexy"
        assert meta["source_type"] == "pdf"
        assert meta["title"] == "Test PDF Guide"
        assert meta["category"] == "nav_guide"
        assert meta["language"] == "en"
        assert meta["page_number"] == 12
        assert meta["session_id"] == "test-session-uuid"
        assert meta["scope"] == "testing"
        assert meta["content_hash"] == "hash12345"
        assert meta["chunk_index"] == i
