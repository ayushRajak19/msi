from pydantic import BaseModel
from typing import Optional, List

class ChatTurn(BaseModel):
    role: str   # "user" or "assistant"
    content: str

class ChatRequest(BaseModel):
    question: str
    language: str = "en"
    session_id: str
    scope: str = "testing"
    history: List[ChatTurn] = []  # last N conversation turns for context

class ChatSource(BaseModel):
    source_id: str
    source_family: str
    title: str
    section: Optional[str] = None
    page_number: Optional[int] = None
    source_url: Optional[str] = None
    excerpt: str
    similarity_score: float

class ChatResponse(BaseModel):
    answer: str
    language: str
    has_sufficient_context: bool
    sources: List[ChatSource]
