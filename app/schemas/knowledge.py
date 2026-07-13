from pydantic import BaseModel
from typing import Optional

class URLIngestRequest(BaseModel):
    url: str
    title: str
    category: str
    language: str
    session_id: str
    scope: str = "testing"

class IngestResponse(BaseModel):
    source_id: str
    job_id: str
    status: str

class SourceResponse(BaseModel):
    id: str
    session_id: str
    scope: str
    source_family: str
    source_type: str
    title: str
    category: str
    language: str
    file_name: Optional[str] = None
    file_path: Optional[str] = None
    source_url: Optional[str] = None
    content_hash: Optional[str] = None
    status: str
    chunks_created: int
    error_message: Optional[str] = None
    created_at: str
    updated_at: str
    indexed_at: Optional[str] = None

class SourcePreviewResponse(BaseModel):
    source_id: str
    title: str
    preview_text: str
    total_chunks: int
