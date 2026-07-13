import os
import re
from pathlib import Path
from app.core.exceptions import InvalidFileException

def sanitize_filename(filename: str) -> str:
    if not filename:
        return "unnamed_file.pdf"
    clean = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", filename)
    clean = clean.lstrip("./\\")
    return clean if clean else "sanitized_file.pdf"

def validate_file_size(file_path: Path, max_size_mb: int) -> None:
    if not file_path.exists():
        raise InvalidFileException("File does not exist.")
    size_bytes = os.path.getsize(file_path)
    max_bytes = max_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise InvalidFileException(f"File size exceeds maximum limit of {max_size_mb} MB")
