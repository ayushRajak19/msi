import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any, List
from llama_index.core import Document
from app.repositories.source_repository import SourceRepository
from app.repositories.job_repository import JobRepository
from app.ingestion.pdf_loader import extract_pdf_pages
from app.ingestion.docx_loader import extract_docx_pages
from app.ingestion.url_loader import fetch_url_content, clean_html_content
from app.ingestion.cleaner import clean_text
from app.ingestion.chunker import chunk_documents
from app.services import embedding_service
from app.services.qdrant_service import QdrantService
from app.utils.hashing import calculate_hash
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("pipeline")

class IngestionPipeline:

    def __init__(self):
        self.source_repo = SourceRepository()
        self.job_repo = JobRepository()
        self.qdrant_service = QdrantService()
        self.settings = get_settings()

    async def run_ingestion_background(self, job_id: str, source_id: str) -> None:
        logger.info(f"Starting background ingestion job={job_id} for source={source_id}")
        
        def update_job_step(status: str, step: str, progress: float, error: str = None, chunks_count: int = 0):
            completed_at = datetime.now(timezone.utc).isoformat() if status == "COMPLETED" else None
            self.job_repo.update(job_id, {
                "status": status,
                "current_step": step,
                "progress_percentage": progress,
                "chunks_created": chunks_count,
                "error_message": error,
                "completed_at": completed_at
            })
            self.source_repo.update(source_id, {
                "status": status,
                "chunks_created": chunks_count,
                "error_message": error,
                "indexed_at": datetime.now(timezone.utc).isoformat() if status == "COMPLETED" else None
            })

        try:
            source = self.source_repo.get_by_id(source_id)
            if not source:
                logger.error(f"Source {source_id} not found in database.")
                return
                
            update_job_step("EXTRACTING", "Extracting content", 10.0)
            
            text_by_page: List[Dict[str, Any]] = []
            extracted_text = ""
            title = source.get("title") or ""
            
            if source.get("source_type") == "pdf":
                file_path = Path(source.get("file_path"))
                text_by_page = await asyncio.to_thread(extract_pdf_pages, file_path)
                extracted_text = "\n\n".join([p["text"] for p in text_by_page])
            elif source.get("source_type") == "docx":
                file_path = Path(source.get("file_path"))
                text_by_page = await asyncio.to_thread(extract_docx_pages, file_path)
                extracted_text = "\n\n".join([p["text"] for p in text_by_page])
            else:
                url = source.get("source_url")
                raw_html = await fetch_url_content(
                    url, 
                    self.settings.allowed_domains_list, 
                    self.settings.URL_REQUEST_TIMEOUT_SECONDS, 
                    self.settings.MAX_URL_CONTENT_MB
                )
                extracted_data = await asyncio.to_thread(clean_html_content, raw_html)
                extracted_text = extracted_data["content"]
                if not source.get("title") or source.get("title") == "Meta Developer App Setup" or source.get("title") == "Meta URL":
                    title = extracted_data["title"]
                    self.source_repo.update(source_id, {"title": title})
                    
            content_hash = calculate_hash(extracted_text)
            
            if source.get("content_hash") == content_hash and source.get("status") == "COMPLETED":
                logger.info(f"Content hash for source {source_id} is unchanged. Skipping re-indexing.")
                update_job_step("COMPLETED", "Completed (Unchanged)", 100.0, chunks_count=source.get("chunks_created", 0))
                return
                
            self.source_repo.update(source_id, {"content_hash": content_hash})
            
            update_job_step("CLEANING", "Cleaning extracted text", 30.0)
            cleaned_text = await asyncio.to_thread(clean_text, extracted_text)
            
            update_job_step("CHUNKING", "Creating document nodes", 50.0)
            
            documents: List[Document] = []
            if source.get("source_type") in ("pdf", "docx"):
                for page in text_by_page:
                    doc = Document(
                        text=page["text"],
                        metadata={
                            "source_id": source_id,
                            "source_family": source.get("source_family"),
                            "source_type": source.get("source_type"),
                            "title": title,
                            "category": source.get("category"),
                            "language": source.get("language"),
                            "file_name": source.get("file_name"),
                            "page_number": page["page_number"],
                            "session_id": source.get("session_id"),
                            "scope": source.get("scope"),
                            "content_hash": content_hash
                        }
                    )
                    documents.append(doc)
            else:
                doc = Document(
                    text=cleaned_text,
                    metadata={
                        "source_id": source_id,
                        "source_family": source.get("source_family"),
                        "source_type": source.get("source_type"),
                        "title": title,
                        "category": source.get("category"),
                        "language": source.get("language"),
                        "source_url": source.get("source_url"),
                        "session_id": source.get("session_id"),
                        "scope": source.get("scope"),
                        "content_hash": content_hash
                    }
                )
                documents.append(doc)
                
            nodes = await asyncio.to_thread(chunk_documents, documents)
            chunks_count = len(nodes)
            
            update_job_step("EMBEDDING", "Generating embeddings", 70.0, chunks_count=chunks_count)
            embedding_model = await asyncio.to_thread(embedding_service.get_embedding_model)
            
            def compute_embeddings():
                for node in nodes:
                    embedding = embedding_model.get_text_embedding(node.get_content(metadata_mode="none"))
                    node.embedding = embedding
            
            await asyncio.to_thread(compute_embeddings)
            
            logger.info(f"Re-indexing: Deleting old Qdrant points for {source_id}...")
            self.qdrant_service.delete_by_source_id(source_id)
            
            logger.info(f"Upserting {chunks_count} vectors to Qdrant...")
            await asyncio.to_thread(self.qdrant_service.upsert_nodes, nodes)
            
            update_job_step("COMPLETED", "Ingestion completed", 100.0, chunks_count=chunks_count)
            logger.info(f"Ingestion successful for source {source_id}, job {job_id}")
            
        except Exception as e:
            logger.error(f"Ingestion failed for job {job_id}: {str(e)}", exc_info=True)
            update_job_step("FAILED", f"Error: {str(e)}", 100.0, error=str(e))
