import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.repositories.source_repository import SourceRepository
from app.repositories.job_repository import JobRepository
from app.services.qdrant_service import QdrantService
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("source_service")

class SourceService:
    def __init__(self):
        self.source_repo = SourceRepository()
        self.job_repo = JobRepository()
        self.qdrant_service = QdrantService()
        self.settings = get_settings()

    def get_source(self, source_id: str) -> Optional[Dict[str, Any]]:
        return self.source_repo.get_by_id(source_id)

    def list_sources(
        self,
        session_id: Optional[str] = None,
        scope: Optional[str] = None,
        source_family: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return self.source_repo.get_all(
            session_id=session_id,
            scope=scope,
            source_family=source_family,
            status=status
        )

    def delete_source(self, source_id: str) -> bool:
        source = self.source_repo.get_by_id(source_id)
        if not source:
            return False
            
        logger.info(f"Deleting source {source_id} ({source.get('title')})")
        
        self.qdrant_service.delete_by_source_id(source_id)
        
        file_path_str = source.get("file_path")
        if file_path_str:
            try:
                p = Path(file_path_str)
                if p.exists() and p.is_file():
                    os.remove(p)
                    logger.info(f"Deleted physical file: {file_path_str}")
            except Exception as e:
                logger.error(f"Failed to delete file {file_path_str}: {str(e)}")
                
        deleted = self.source_repo.delete(source_id)
        return deleted

    def clear_session(self, session_id: str) -> Dict[str, Any]:
        logger.info(f"Clearing all test session data for session_id: {session_id}")
        
        sources = self.source_repo.get_all(session_id=session_id)
        self.qdrant_service.delete_by_session_id(session_id)
        
        deleted_files_count = 0
        for src in sources:
            file_path_str = src.get("file_path")
            if file_path_str:
                try:
                    p = Path(file_path_str)
                    if p.exists() and p.is_file():
                        os.remove(p)
                        deleted_files_count += 1
                except Exception as e:
                    logger.error(f"Failed to delete file {file_path_str}: {str(e)}")
                    
        jobs_deleted = self.job_repo.delete_by_session(session_id)
        sources_deleted = self.source_repo.delete_by_session(session_id)
        
        return {
            "session_id": session_id,
            "sources_deleted": sources_deleted,
            "jobs_deleted": jobs_deleted,
            "files_deleted": deleted_files_count
        }
