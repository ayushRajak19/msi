from fastapi import Request
from fastapi.responses import JSONResponse
from app.core.logging import request_id_var, get_logger
import traceback

logger = get_logger("exceptions")

class WhalexyException(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)

class InvalidFileException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("INVALID_FILE", message, 400)

class OversizedPDFException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("OVERSIZED_PDF", message, 400)

class EmptyPDFException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("EMPTY_PDF", message, 400)

class EncryptedPDFException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("ENCRYPTED_PDF", message, 400)

class ScannedPDFException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("SCANNED_PDF", message, 400)

class InvalidURLException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("INVALID_URL", message, 400)

class DisallowedDomainException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("DISALLOWED_DOMAIN", message, 400)

class SSRFAttemptException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("SSRF_ATTEMPT", message, 400)

class URLTimeoutException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("URL_TIMEOUT", message, 408)

class ExtractionFailureException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("EXTRACTION_FAILURE", message, 422)

class MissingGroqConfigException(WhalexyException):
    def __init__(self, message: str = "Groq is not configured properly."):
        super().__init__("MISSING_GROQ_CONFIG", message, 503)

class GroqAuthException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("GROQ_AUTH_ERROR", message, 401)

class GroqRateLimitException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("GROQ_RATE_LIMIT", message, 429)

class QdrantConnectionException(WhalexyException):
    def __init__(self, message: str):
        super().__init__("QDRANT_CONNECTION_FAILURE", message, 503)

class NoRelevantDocumentationException(WhalexyException):
    def __init__(self, message: str = "I could not find this information in the available Whalexy or Meta documentation."):
        super().__init__("NO_RELEVANT_DOCUMENTATION", message, 404)

class SourceNotFoundException(WhalexyException):
    def __init__(self, message: str = "Source not found."):
        super().__init__("SOURCE_NOT_FOUND", message, 404)

class JobNotFoundException(WhalexyException):
    def __init__(self, message: str = "Job not found."):
        super().__init__("JOB_NOT_FOUND", message, 404)

class InternalServerErrorException(WhalexyException):
    def __init__(self, message: str = "Internal server error occurred."):
        super().__init__("INTERNAL_SERVER_ERROR", message, 500)

async def whalexy_exception_handler(request: Request, exc: WhalexyException):
    req_id = request_id_var.get()
    logger.error(f"Error {exc.code} in {request.url.path}: {exc.message}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "request_id": req_id
            }
        }
    )

async def generic_exception_handler(request: Request, exc: Exception):
    req_id = request_id_var.get()
    logger.error(f"Unhandled internal error in {request.url.path}: {str(exc)}\n{traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "Internal server error occurred.",
                "request_id": req_id
            }
        }
    )
