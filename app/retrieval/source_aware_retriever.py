from typing import List, Any
from llama_index.core import VectorStoreIndex
from llama_index.core.schema import NodeWithScore
from llama_index.core.vector_stores.types import MetadataFilters, ExactMatchFilter
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("source_aware_retriever")

class SourceAwareRetriever:
    def __init__(self, index: VectorStoreIndex):
        self.index = index
        self.settings = get_settings()

    def retrieve(self, query_str: str, session_id: str, scope: str) -> List[NodeWithScore]:
        logger.info(f"Retrieving for session={session_id}, scope={scope}, query='{query_str}'")
        
        # 1. Retrieve top K Whalexy chunks

        whalexy_filters = MetadataFilters(filters=[
            ExactMatchFilter(key="session_id", value=session_id),
            ExactMatchFilter(key="scope", value=scope),
            ExactMatchFilter(key="source_family", value="whalexy")
        ])
        whalexy_retriever = self.index.as_retriever(
            similarity_top_k=self.settings.TOP_K_PER_SOURCE,
            filters=whalexy_filters
        )
        whalexy_results = whalexy_retriever.retrieve(query_str)
        logger.info(f"Retrieved {len(whalexy_results)} Whalexy nodes")
        
        # 2. Retrieve top K Meta chunks
        meta_filters = MetadataFilters(filters=[
            ExactMatchFilter(key="session_id", value=session_id),
            ExactMatchFilter(key="scope", value=scope),
            ExactMatchFilter(key="source_family", value="meta")
        ])
        meta_retriever = self.index.as_retriever(
            similarity_top_k=self.settings.TOP_K_PER_SOURCE,
            filters=meta_filters
        )
        meta_results = meta_retriever.retrieve(query_str)
        logger.info(f"Retrieved {len(meta_results)} Meta nodes")
        
        # 3. Merge and deduplicate by node ID
        seen_node_ids = set()
        merged: List[NodeWithScore] = []
        for node_with_score in (whalexy_results + meta_results):
            node_id = node_with_score.node.node_id
            if node_id not in seen_node_ids:
                seen_node_ids.add(node_id)
                merged.append(node_with_score)
                
        # 4. Filter by score
        filtered = [
            n for n in merged 
            if n.score is not None and n.score >= self.settings.MIN_RELEVANCE_SCORE
        ]
        logger.info(f"Filtered to {len(filtered)} nodes above score threshold {self.settings.MIN_RELEVANCE_SCORE}")
        
        # 5. Sort by similarity score descending
        filtered.sort(key=lambda x: x.score, reverse=True)
        
        # 6. Keep up to FINAL_CONTEXT_LIMIT
        final_results = filtered[:self.settings.FINAL_CONTEXT_LIMIT]
        logger.info(f"Final context has {len(final_results)} nodes")
        return final_results
