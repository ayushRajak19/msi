from typing import Optional
import secrets
from fastapi import Header, Depends
from app.core.config import get_settings, Settings
from app.core.exceptions import WhalexyException

async def verify_internal_api_key(
    x_internal_api_key: Optional[str] = Header(None, alias="X-Internal-API-Key", description="Internal API authentication key"),
    settings: Settings = Depends(get_settings)
) -> None:
    if not x_internal_api_key:
        raise WhalexyException("UNAUTHORIZED", "Missing X-Internal-API-Key header", 401)

    
    if not secrets.compare_digest(x_internal_api_key, settings.INTERNAL_API_KEY):
        raise WhalexyException("UNAUTHORIZED", "Invalid X-Internal-API-Key header", 401)
