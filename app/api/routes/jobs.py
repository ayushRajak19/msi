from fastapi import APIRouter, Depends
from app.api.dependencies import verify_internal_api_key
from app.services.job_service import JobService
from app.schemas.job import JobResponse
from app.core.exceptions import JobNotFoundException

router = APIRouter(prefix="/v1/jobs", dependencies=[Depends(verify_internal_api_key)])
job_service = JobService()

@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str):
    job = job_service.get_job(job_id)
    if not job:
        raise JobNotFoundException(f"Ingestion job {job_id} not found.")
    return JobResponse(
        job_id=job["id"],
        source_id=job["source_id"],
        session_id=job["session_id"],
        job_type=job["job_type"],
        status=job["status"],
        current_step=job["current_step"],
        progress_percentage=job["progress_percentage"],
        chunks_created=job["chunks_created"],
        error_message=job.get("error_message"),
        created_at=job["created_at"],
        started_at=job.get("started_at"),
        completed_at=job.get("completed_at"),
        updated_at=job["updated_at"]
    )
