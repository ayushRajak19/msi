from pydantic import BaseModel
from typing import Optional

class JobResponse(BaseModel):
    job_id: str
    source_id: str
    session_id: str
    job_type: str
    status: str
    current_step: str
    progress_percentage: float
    chunks_created: int
    error_message: Optional[str] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    updated_at: str
