import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from app.core.exceptions import WhalexyException, whalexy_exception_handler, generic_exception_handler
from app.core.logging import request_id_var, get_logger
from app.repositories.database import init_db
from app.api.routes import health, knowledge, jobs, chat

logger = get_logger("main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Whalexy AI Service setup...")
    init_db()
    yield
    logger.info("Shutting down Whalexy AI Service...")

app = FastAPI(
    title="Whalexy AI Service",
    description="Documentation guidance chatbot service for Whalexy platform",
    version="1.0.0",
    lifespan=lifespan
)

# Register custom handlers
app.add_exception_handler(WhalexyException, whalexy_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_var.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_var.reset(token)

# Include API endpoints
app.include_router(health.router)
app.include_router(knowledge.router)
app.include_router(jobs.router)
app.include_router(chat.router)
