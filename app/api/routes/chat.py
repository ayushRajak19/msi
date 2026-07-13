from fastapi import APIRouter, Depends
from app.api.dependencies import verify_internal_api_key
from app.schemas.chat import ChatRequest, ChatResponse
from app.retrieval.query_engine import DocumentationQueryEngine

router = APIRouter(prefix="/v1", dependencies=[Depends(verify_internal_api_key)])

@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    query_engine = DocumentationQueryEngine()
    res = query_engine.query(
        question=request.question,
        session_id=request.session_id,
        scope=request.scope,
        language=request.language,
        history=[turn.model_dump() for turn in request.history]
    )
    return ChatResponse(**res)
