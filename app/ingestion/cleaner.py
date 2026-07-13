from app.utils.text import normalize_whitespace

def clean_text(text: str) -> str:
    return normalize_whitespace(text)
