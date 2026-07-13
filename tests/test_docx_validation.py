import pytest
import zipfile
import io
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.ingestion.docx_loader import extract_docx_pages
from app.core.exceptions import InvalidFileException

client = TestClient(app)
HEADERS = {"X-Internal-API-Key": "test-secret-key"}

def create_mock_docx(paragraphs: list) -> bytes:
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w") as zf:
        xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        xml += '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        xml += '<w:body>'
        for p in paragraphs:
            xml += f'<w:p><w:r><w:t>{p}</w:t></w:r></w:p>'
        xml += '</w:body></w:document>'
        zf.writestr("word/document.xml", xml.encode("utf-8"))
    return bio.getvalue()

def test_extract_docx_success(tmp_path):
    docx_bytes = create_mock_docx(["Hello world", "This is paragraph 2", "A third paragraph"])
    p = tmp_path / "test.docx"
    p.write_bytes(docx_bytes)
    
    pages = extract_docx_pages(p)
    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert "Hello world" in pages[0]["text"]
    assert "This is paragraph 2" in pages[0]["text"]

def test_extract_docx_empty(tmp_path):
    docx_bytes = create_mock_docx([])
    p = tmp_path / "empty.docx"
    p.write_bytes(docx_bytes)
    
    with pytest.raises(InvalidFileException):
        extract_docx_pages(p)

def test_upload_docx_success():
    docx_bytes = create_mock_docx(["Document info about Whalexy channel partner program."])
    files = {"file": ("test.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    data = {
        "title": "DOCX Test Title",
        "category": "test_cat",
        "language": "en",
        "session_id": "test-session-docx",
        "scope": "testing"
    }
    
    response = client.post("/v1/knowledge/pdf", files=files, data=data, headers=HEADERS)
    assert response.status_code == 202
    assert "source_id" in response.json()
    assert "job_id" in response.json()
