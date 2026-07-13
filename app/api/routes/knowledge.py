import uuid
import os
from pathlib import Path
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, UploadFile, File, Form, BackgroundTasks
from app.api.dependencies import verify_internal_api_key
from app.core.config import get_settings
from app.core.exceptions import (
    InvalidFileException, 
    OversizedPDFException, 
    SourceNotFoundException
)
from app.repositories.source_repository import SourceRepository
from app.repositories.job_repository import JobRepository
from app.services.source_service import SourceService
from app.services.qdrant_service import QdrantService
from app.ingestion.pipeline import IngestionPipeline
from app.schemas.knowledge import IngestResponse, SourceResponse, SourcePreviewResponse, URLIngestRequest
from app.utils.files import sanitize_filename
from app.utils.urls import validate_and_resolve_url

router = APIRouter(dependencies=[Depends(verify_internal_api_key)])
source_repo = SourceRepository()
job_repo = JobRepository()

def get_source_service() -> SourceService:
    return SourceService()

def get_qdrant_service() -> QdrantService:
    return QdrantService()

def get_pipeline() -> IngestionPipeline:
    return IngestionPipeline()


@router.post("/v1/knowledge/pdf", status_code=202, response_model=IngestResponse)
async def upload_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form(...),
    language: str = Form(...),
    session_id: str = Form(...),
    scope: str = Form("testing")
):
    settings = get_settings()
    
    filename_lower = file.filename.lower() if file.filename else ""
    if not filename_lower or not (filename_lower.endswith(".pdf") or filename_lower.endswith(".docx")):
        raise InvalidFileException("Only PDF and DOCX files are supported.")
        
    allowed_content_types = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream"
    ]
    if file.content_type not in allowed_content_types:
        raise InvalidFileException("Uploaded file MIME type must be application/pdf or DOCX.")
        
    file_id = str(uuid.uuid4())
    ext = ".docx" if filename_lower.endswith(".docx") else ".pdf"
    disk_filename = f"{file_id}{ext}"
    
    uploads_dir = settings.uploads_dir
    uploads_dir.mkdir(parents=True, exist_ok=True)
    temp_file_path = uploads_dir / disk_filename
    
    max_bytes = settings.MAX_PDF_SIZE_MB * 1024 * 1024
    total_bytes = 0
    
    try:
        with open(temp_file_path, "wb") as f:
            while chunk := await file.read(8192):
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise OversizedPDFException(f"File exceeds the maximum size limit of {settings.MAX_PDF_SIZE_MB} MB.")
                f.write(chunk)
    except Exception as e:
        if temp_file_path.exists():
            os.remove(temp_file_path)
        raise e
        
    source_id = file_id
    sanitized_orig_name = sanitize_filename(file.filename)
    
    now = datetime.now(timezone.utc).isoformat()
    source_repo.create({
        "id": source_id,
        "session_id": session_id,
        "scope": scope,
        "source_family": "whalexy",
        "source_type": "docx" if filename_lower.endswith(".docx") else "pdf",
        "title": title,
        "category": category,
        "language": language,
        "file_name": sanitized_orig_name,
        "file_path": str(temp_file_path),
        "source_url": None,
        "content_hash": None,
        "status": "PENDING",
        "chunks_created": 0,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
        "indexed_at": None
    })
    
    job_id = str(uuid.uuid4())
    job_repo.create({
        "id": job_id,
        "source_id": source_id,
        "session_id": session_id,
        "job_type": "ingestion",
        "status": "PENDING",
        "current_step": "Job submitted",
        "progress_percentage": 0.0,
        "chunks_created": 0,
        "error_message": None,
        "created_at": now,
        "started_at": None,
        "completed_at": None,
        "updated_at": now
    })
    
    pipeline = get_pipeline()
    background_tasks.add_task(pipeline.run_ingestion_background, job_id, source_id)
    
    return IngestResponse(
        source_id=source_id,
        job_id=job_id,
        status="PENDING"
    )


@router.post("/v1/knowledge/url", status_code=202, response_model=IngestResponse)
def add_url(request: URLIngestRequest, background_tasks: BackgroundTasks):
    settings = get_settings()
    
    # Fail fast domain checks
    try:
        validate_and_resolve_url(request.url, settings.allowed_domains_list)
    except Exception as e:
        raise e
        
    source_id = str(uuid.uuid4())
    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    
    source_repo.create({
        "id": source_id,
        "session_id": request.session_id,
        "scope": request.scope,
        "source_family": "meta",
        "source_type": "url",
        "title": request.title,
        "category": request.category,
        "language": request.language,
        "file_name": None,
        "file_path": None,
        "source_url": request.url,
        "content_hash": None,
        "status": "PENDING",
        "chunks_created": 0,
        "error_message": None,
        "created_at": now,
        "updated_at": now,
        "indexed_at": None
    })
    
    job_repo.create({
        "id": job_id,
        "source_id": source_id,
        "session_id": request.session_id,
        "job_type": "ingestion",
        "status": "PENDING",
        "current_step": "Job submitted",
        "progress_percentage": 0.0,
        "chunks_created": 0,
        "error_message": None,
        "created_at": now,
        "started_at": None,
        "completed_at": None,
        "updated_at": now
    })
    
    pipeline = get_pipeline()
    background_tasks.add_task(pipeline.run_ingestion_background, job_id, source_id)
    
    return IngestResponse(
        source_id=source_id,
        job_id=job_id,
        status="PENDING"
    )


@router.get("/v1/knowledge/sources", response_model=List[SourceResponse])
def list_sources(
    session_id: Optional[str] = None,
    scope: Optional[str] = None,
    source_family: Optional[str] = None,
    status: Optional[str] = None
):
    source_service = get_source_service()
    sources = source_service.list_sources(
        session_id=session_id,
        scope=scope,
        source_family=source_family,
        status=status
    )
    return [SourceResponse(**s) for s in sources]


@router.get("/v1/knowledge/sources/{source_id}", response_model=SourceResponse)
def get_source_details(source_id: str):
    source_service = get_source_service()
    source = source_service.get_source(source_id)
    if not source:
        raise SourceNotFoundException(f"Source {source_id} not found.")
    return SourceResponse(**source)


@router.get("/v1/knowledge/sources/{source_id}/preview", response_model=SourcePreviewResponse)
def get_source_preview(source_id: str):
    source_service = get_source_service()
    qdrant_service = get_qdrant_service()
    source = source_service.get_source(source_id)
    if not source:
        raise SourceNotFoundException(f"Source {source_id} not found.")
        
    preview_text = qdrant_service.get_source_preview(source_id)
    
    return SourcePreviewResponse(
        source_id=source_id,
        title=source["title"],
        preview_text=preview_text,
        total_chunks=source.get("chunks_created", 0)
    )


@router.post("/v1/knowledge/sources/{source_id}/reindex", status_code=202, response_model=IngestResponse)
def reindex_source(source_id: str, background_tasks: BackgroundTasks):
    source_service = get_source_service()
    pipeline = get_pipeline()
    source = source_service.get_source(source_id)
    if not source:
        raise SourceNotFoundException(f"Source {source_id} not found.")
        
    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    
    job_repo.create({
        "id": job_id,
        "source_id": source_id,
        "session_id": source["session_id"],
        "job_type": "reindex",
        "status": "PENDING",
        "current_step": "Re-indexing submitted",
        "progress_percentage": 0.0,
        "chunks_created": 0,
        "error_message": None,
        "created_at": now,
        "started_at": None,
        "completed_at": None,
        "updated_at": now
    })
    
    source_repo.update(source_id, {
        "status": "PENDING",
        "error_message": None
    })
    
    background_tasks.add_task(pipeline.run_ingestion_background, job_id, source_id)
    
    return IngestResponse(
        source_id=source_id,
        job_id=job_id,
        status="PENDING"
    )


@router.delete("/v1/knowledge/sources/{source_id}")
def delete_source(source_id: str):
    source_service = get_source_service()
    deleted = source_service.delete_source(source_id)
    if not deleted:
        raise SourceNotFoundException(f"Source {source_id} not found.")
    return {"message": f"Source {source_id} deleted successfully."}


@router.delete("/v1/test/sessions/{session_id}")
def clear_session(session_id: str):
    source_service = get_source_service()
    res = source_service.clear_session(session_id)
    return res

