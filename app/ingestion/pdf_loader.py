from pathlib import Path
from typing import List, Dict, Any
from pypdf import PdfReader
from app.core.exceptions import (
    EmptyPDFException, 
    EncryptedPDFException, 
    ScannedPDFException, 
    InvalidFileException
)

def extract_pdf_pages(file_path: Path) -> List[Dict[str, Any]]:
    try:
        reader = PdfReader(str(file_path))
    except Exception as e:
        raise InvalidFileException(f"Failed to parse PDF file: {str(e)}")
        
    if len(reader.pages) == 0:
        raise EmptyPDFException("The PDF file is empty.")
        
    if reader.is_encrypted:
        raise EncryptedPDFException("The PDF file is encrypted and cannot be processed.")
        
    pages = []
    has_any_text = False
    
    for i, page in enumerate(reader.pages):
        page_num = i + 1
        try:
            text = page.extract_text() or ""
            text_stripped = text.strip()
            if text_stripped:
                has_any_text = True
            pages.append({
                "page_number": page_num,
                "text": text_stripped
            })
        except Exception as e:
            # Log or handle page read error if necessary
            pass
            
    if not has_any_text:
        raise ScannedPDFException(
            "The PDF does not contain extractable text. OCR is not enabled in this version."
        )
        
    return pages
