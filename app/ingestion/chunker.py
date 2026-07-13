from typing import List
from llama_index.core import Document
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import TextNode
from app.core.config import get_settings

def chunk_documents(documents: List[Document]) -> List[TextNode]:
    settings = get_settings()
    splitter = SentenceSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP
    )
    
    nodes = splitter.get_nodes_from_documents(documents)
    
    for i, node in enumerate(nodes):
        node.metadata["chunk_index"] = i
        # Ensure section_title and page_number have default None in metadata if not present
        if "section_title" not in node.metadata:
            node.metadata["section_title"] = None
        if "page_number" not in node.metadata:
            node.metadata["page_number"] = None
        if "source_url" not in node.metadata:
            node.metadata["source_url"] = None
        if "file_name" not in node.metadata:
            node.metadata["file_name"] = None
            
    return nodes
