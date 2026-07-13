import html
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Dict, Any
from app.core.exceptions import InvalidFileException

_HTML_TAG_RE = re.compile(r'<[^>]+>')

def _clean_paragraph(text: str) -> str:
    """Strip HTML tags and decode HTML entities from a paragraph string."""
    text = _HTML_TAG_RE.sub(' ', text)   # remove <tag> and </tag>
    text = html.unescape(text)           # decode &amp; &nbsp; etc.
    return ' '.join(text.split())        # collapse whitespace

def extract_docx_pages(file_path: Path) -> List[Dict[str, Any]]:
    WORD_NAMESPACE = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    PARA = WORD_NAMESPACE + 'p'
    TEXT = WORD_NAMESPACE + 't'
    
    try:
        with zipfile.ZipFile(str(file_path)) as docx:
            tree = ET.fromstring(docx.read('word/document.xml'))
    except Exception as e:
        raise InvalidFileException(f"Failed to parse DOCX file: {str(e)}")
        
    paragraphs = []
    for paragraph in tree.iter(PARA):
        texts = [node.text for node in paragraph.iter(TEXT) if node.text]
        if texts:
            cleaned = _clean_paragraph(''.join(texts))
            if cleaned:
                paragraphs.append(cleaned)
            
    # Filter empty paragraphs
    paragraphs = [p for p in paragraphs if p]
    
    if not paragraphs:
        raise InvalidFileException("The DOCX file contains no extractable text.")
        
    # Group paragraphs into pseudo-pages of ~1500 characters to mimic PDF layout
    pages = []
    current_page_text = []
    current_length = 0
    page_number = 1
    
    for p in paragraphs:
        current_page_text.append(p)
        current_length += len(p)
        if current_length >= 1500:
            pages.append({
                "page_number": page_number,
                "text": "\n\n".join(current_page_text)
            })
            current_page_text = []
            current_length = 0
            page_number += 1
            
    if current_page_text:
        pages.append({
            "page_number": page_number,
            "text": "\n\n".join(current_page_text)
        })
        
    return pages
