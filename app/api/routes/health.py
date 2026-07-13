from fastapi import APIRouter
from app.core.config import get_settings
from app.repositories.database import get_db_connection
from app.services import qdrant_service
from app.core.logging import get_logger

logger = get_logger("health_route")
router = APIRouter()

@router.get("/health")
def health_check():
    settings = get_settings()
    
    db_status = "connected"
    try:
        conn = get_db_connection()
        conn.execute("SELECT 1")
        conn.close()
    except Exception as e:
        logger.error(f"Health check: Database connection failed: {str(e)}")
        db_status = "disconnected"
        
    qdrant_status = "connected"
    try:
        client = qdrant_service.get_qdrant_client()

        client.get_collections()
    except Exception as e:
        logger.error(f"Health check: Qdrant connection failed: {str(e)}")
        qdrant_status = "disconnected"
        
    groq_configured = False
    if settings.GROQ_API_KEY and settings.GROQ_API_KEY.strip():
        groq_configured = True
        
    status = "healthy"
    if db_status == "disconnected" or qdrant_status == "disconnected":
        status = "unhealthy"
        
    return {
        "status": status,
        "service": "whalexy-ai-service",
        "qdrant": qdrant_status,
        "database": db_status,
        "groq_configured": groq_configured
    }
