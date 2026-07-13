import logging
import re
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

SECRET_PATTERNS = [
    re.compile(r"([a-zA-Z0-9_\-\.]*(?:api[-_]?key|secret|token|password|bearer|auth|x-internal-api-key)[a-zA-Z0-9_\-\.]*)([\s:=\'\"]+)([a-zA-Z0-9_\-\.]{6,})", re.IGNORECASE)
]

def mask_secrets(message: str) -> str:
    if not isinstance(message, str):
        return message
    for pattern in SECRET_PATTERNS:
        def replace_match(match):
            key = match.group(1)
            delimiter = match.group(2)
            secret = match.group(3)
            if len(secret) <= 6:
                masked = "******"
            else:
                masked = secret[:2] + "******" + secret[-2:]
            return f"{key}{delimiter}{masked}"
        message = pattern.sub(replace_match, message)
    return message

class MaskingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        record.request_id = request_id_var.get()
        original_msg = record.msg
        if isinstance(original_msg, str):
            record.msg = mask_secrets(original_msg)
        
        result = super().format(record)
        record.msg = original_msg
        return result

def get_logger(name: str = "whalexy_ai") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = MaskingFormatter(
            "[%(asctime)s] [%(levelname)s] [ReqID: %(request_id)s] %(name)s: %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False
        
    return logger

logger = get_logger()
