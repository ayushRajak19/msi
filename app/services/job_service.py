from typing import Optional, Dict, Any
from app.repositories.job_repository import JobRepository

class JobService:
    def __init__(self):
        self.job_repo = JobRepository()

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.job_repo.get_by_id(job_id)
