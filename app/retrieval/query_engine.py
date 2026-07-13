from typing import Dict, Any, List, Optional
from llama_index.core import VectorStoreIndex, StorageContext
from llama_index.core.schema import NodeWithScore
from llama_index.core.llms import ChatMessage, MessageRole
from app.services import embedding_service, qdrant_service, groq_service
from app.retrieval.source_aware_retriever import SourceAwareRetriever
from app.prompts.documentation_assistant import SYSTEM_PROMPT
from app.core.config import get_settings

from app.core.logging import get_logger

logger = get_logger("query_engine")

def get_vector_index() -> VectorStoreIndex:
    vector_store = qdrant_service.get_vector_store()
    embed_model = embedding_service.get_embedding_model()
    StorageContext.from_defaults(vector_store=vector_store)
    return VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=embed_model
    )

class DocumentationQueryEngine:
    def __init__(self):
        self.index = get_vector_index()
        self.retriever = SourceAwareRetriever(self.index)
        self.settings = get_settings()

    def correct_query(self, query: str, recent_history: Optional[List[Dict]] = None) -> str:
        """
        NLU query rewriter.
        - Fixes spelling, casing, and typos.
        - Expands single acronyms (e.g. TAM -> Total Addressable Market).
        - Resolves follow-up / vague references using the last conversation turn
          (e.g. "tell me more brief" -> "Tell me more about Whalexy, briefly").
        Falls back to original query on any error.
        """
        if not query or len(query.strip()) < 3:
            return query

        # Build optional conversation context snippet for reference resolution
        context_snippet = ""
        if recent_history:
            # Include only the last assistant reply to ground the reference
            for turn in reversed(recent_history):
                if turn.get("role") == "assistant":
                    last_answer = turn["content"][:300]
                    context_snippet = (
                        f"\n\nFor context, the previous assistant reply was:\n\"{last_answer}\""
                    )
                    break

        prompt = (
            "You are an NLU query rewriter for a retrieval-augmented generation (RAG) system. "
            "Your job is to rewrite the user's latest message into a clear, self-contained search query "
            "that can be sent to a vector database. Follow these rules:\n"
            "1. Fix spelling mistakes, typos, and grammatical errors.\n"
            "2. If the message is a vague follow-up (e.g. 'tell me more', 'explain further', 'more details', "
            "'tell me more brief', 'what about that?'), resolve the reference using the previous context "
            "and rewrite it as a specific, standalone question.\n"
            "3. If the query is a single short abbreviation or acronym (e.g. TAM, CRM, API), expand it.\n"
            "4. Convert all-caps to standard sentence case, but preserve standard acronyms.\n"
            "5. Do NOT change proper nouns or brand names unless they are clear typos.\n"
            "6. Output ONLY the rewritten query string. No quotes, no explanations.\n"
            f"{context_snippet}\n\n"
            f"User message: {query}\n"
            "Rewritten query:"
        )

        messages = [ChatMessage(role=MessageRole.USER, content=prompt)]

        try:
            llm = groq_service.get_groq_llm()
            response = llm.chat(messages)
            corrected = response.message.content.strip()
            # Strip any wrapping quotes the LLM might add
            if (corrected.startswith('"') and corrected.endswith('"')) or \
               (corrected.startswith("'") and corrected.endswith("'")):
                corrected = corrected[1:-1].strip()
            logger.info(f"NLU rewrite: '{query}' -> '{corrected}'")
            return corrected
        except Exception as e:
            logger.warning(f"Query rewrite failed: {str(e)}. Using original.")
            return query

    def query(
        self,
        question: str,
        session_id: str,
        scope: str,
        language: str = "en",
        history: List[Dict] = None
    ) -> Dict[str, Any]:
        history = history or []

        # Rewrite query with last conversation turn for reference resolution
        corrected_question = self.correct_query(question, recent_history=history[-2:])

        nodes = self.retriever.retrieve(corrected_question, session_id, scope)

        context_parts = []
        for i, node_with_score in enumerate(nodes):
            meta = node_with_score.node.metadata
            title = meta.get("title") or "Documentation"
            family = meta.get("source_family") or "unknown"

            citation_info = f"Source: {title} ({family})"
            if meta.get("page_number"):
                citation_info += f", Page {meta.get('page_number')}"
            elif meta.get("section_title"):
                citation_info += f", Section {meta.get('section_title')}"

            text = node_with_score.node.get_content(metadata_mode="none")
            context_parts.append(f"[{i+1}] {citation_info}\nContent:\n{text}")

        context_str = (
            "\n\n".join(context_parts)
            if context_parts
            else "(No documentation context was retrieved for this query.)"
        )
        has_sufficient_context = len(nodes) > 0

        system_content = SYSTEM_PROMPT.format(context_str=context_str)

        # Build message list: system prompt + last 5 Q&A turns + current question
        messages = [ChatMessage(role=MessageRole.SYSTEM, content=system_content)]
        for turn in history[-10:]:  # last 5 Q&A pairs = up to 10 messages
            role = MessageRole.USER if turn["role"] == "user" else MessageRole.ASSISTANT
            messages.append(ChatMessage(role=role, content=turn["content"]))
        messages.append(
            ChatMessage(
                role=MessageRole.USER,
                content=f"Question: {corrected_question}\nRespond in language: {language}"
            )
        )

        llm = groq_service.get_groq_llm()
        logger.info(f"Calling Groq LLM (has_context={has_sufficient_context}, rewritten='{corrected_question}')...")
        response = llm.chat(messages)

        answer = response.message.content

        sources = []
        for node_with_score in nodes:
            meta = node_with_score.node.metadata
            sources.append({
                "source_id": meta.get("source_id"),
                "source_family": meta.get("source_family"),
                "title": meta.get("title"),
                "section": meta.get("section_title"),
                "page_number": meta.get("page_number"),
                "source_url": meta.get("source_url"),
                "excerpt": node_with_score.node.get_content(metadata_mode="none")[:300] + "...",
                "similarity_score": round(node_with_score.score, 4) if node_with_score.score is not None else 0.0
            })

        return {
            "answer": answer,
            "language": language,
            "has_sufficient_context": has_sufficient_context,
            "sources": sources
        }
