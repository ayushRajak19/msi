from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception
import httpx
from llama_index.llms.groq import Groq
from app.core.config import get_settings
from app.core.exceptions import MissingGroqConfigException, GroqAuthException, GroqRateLimitException
from app.core.logging import get_logger

logger = get_logger("groq_service")

def is_temporary_error(exception: Exception) -> bool:
    try:
        from groq import APIStatusError, APIConnectionError
        if isinstance(exception, APIConnectionError):
            return True
        if isinstance(exception, APIStatusError):
            return exception.status_code == 429 or exception.status_code >= 500
    except ImportError:
        pass
        
    if isinstance(exception, (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError)):
        return True
        
    exc_str = str(exception).lower()
    if "rate limit" in exc_str or "429" in exc_str or "503" in exc_str or "timeout" in exc_str:
        return True
        
    return False

groq_retry_decorator = retry(
    retry=retry_if_exception(is_temporary_error),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True
)

class RetryableGroq(Groq):
    @groq_retry_decorator
    def chat(self, *args, **kwargs):
        try:
            return super().chat(*args, **kwargs)
        except Exception as e:
            self._handle_exception(e)
            
    @groq_retry_decorator
    def complete(self, *args, **kwargs):
        try:
            return super().complete(*args, **kwargs)
        except Exception as e:
            self._handle_exception(e)
            
    def _handle_exception(self, e: Exception):
        try:
            from groq import APIStatusError
            if isinstance(e, APIStatusError):
                if e.status_code == 401:
                    logger.error(f"Groq auth error (401): {str(e)}")
                    raise GroqAuthException("Groq API authentication failed. Please check your credentials.")
                if e.status_code == 429:
                    logger.error(f"Groq rate limit error (429): {str(e)}")
                    raise GroqRateLimitException("Groq API rate limit exceeded. Please try again later.")
        except ImportError:
            pass
        
        logger.error(f"Groq API error: {str(e)}")
        raise e

def get_groq_llm() -> RetryableGroq:
    settings = get_settings()
    # Check configuration
    if not settings.GROQ_API_KEY or not settings.GROQ_API_KEY.strip():
        raise MissingGroqConfigException("GROQ_API_KEY environment variable is missing or empty.")
    if not settings.GROQ_MODEL or not settings.GROQ_MODEL.strip():
        raise MissingGroqConfigException("GROQ_MODEL environment variable is missing or empty.")
        
    try:
        logger.info(f"Initializing Groq LLM with model: {settings.GROQ_MODEL}")
        return RetryableGroq(
            model=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY
        )
    except Exception as e:
        logger.error(f"Failed to initialize Groq LLM: {str(e)}")
        raise MissingGroqConfigException(f"Failed to initialize Groq: {str(e)}")
