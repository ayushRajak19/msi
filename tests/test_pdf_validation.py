import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from pathlib import Path
from app.main import app
from app.ingestion.pdf_loader import extract_pdf_pages
from app.core.exceptions import (
    EmptyPDFException, 
    EncryptedPDFException, 
    ScannedPDFException, 
    InvalidFileException
)

client = TestClient(app)
HEADERS = {"X-Internal-API-Key": "test-secret-key"}

def test_upload_non_pdf_rejected():
    files = {"file": ("test.txt", b"dummy content", "text/plain")}
    data = {
        "title": "Test Title",
        "category": "test_cat",
        "language": "en",
        "session_id": "test-session",
        "scope": "testing"
    }
    response = client.post("/v1/knowledge/pdf", files=files, data=data, headers=HEADERS)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_FILE"

def test_upload_wrong_mime_rejected():
    files = {"file": ("test.pdf", b"dummy content", "text/plain")}
    data = {
        "title": "Test Title",
        "category": "test_cat",
        "language": "en",
        "session_id": "test-session",
        "scope": "testing"
    }
    response = client.post("/v1/knowledge/pdf", files=files, data=data, headers=HEADERS)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_FILE"

def test_upload_unauthorized():
    files = {"file": ("test.pdf", b"%PDF-1.4 dummy", "application/pdf")}
    data = {
        "title": "Test Title",
        "category": "test_cat",
        "language": "en",
        "session_id": "test-session",
        "scope": "testing"
    }
    response = client.post("/v1/knowledge/pdf", files=files, data=data)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"

@patch("app.ingestion.pdf_loader.PdfReader")
def test_extract_pdf_encrypted(mock_reader_class, tmp_path):
    mock_reader = MagicMock()
    mock_reader.is_encrypted = True
    mock_reader.pages = [MagicMock()]
    mock_reader_class.return_value = mock_reader
    
    p = tmp_path / "encrypted.pdf"
    p.write_bytes(b"dummy")
    
    with pytest.raises(EncryptedPDFException):
        extract_pdf_pages(p)

@patch("app.ingestion.pdf_loader.PdfReader")
def test_extract_pdf_empty(mock_reader_class, tmp_path):
    mock_reader = MagicMock()
    mock_reader.is_encrypted = False
    mock_reader.pages = []
    mock_reader_class.return_value = mock_reader
    
    p = tmp_path / "empty.pdf"
    p.write_bytes(b"dummy")
    
    with pytest.raises(EmptyPDFException):
        extract_pdf_pages(p)

@patch("app.ingestion.pdf_loader.PdfReader")
def test_extract_pdf_no_text_scanned(mock_reader_class, tmp_path):
    mock_reader = MagicMock()
    mock_reader.is_encrypted = False
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "   "  # whitespace only
    mock_reader.pages = [mock_page]
    mock_reader_class.return_value = mock_reader
    
    p = tmp_path / "scanned.pdf"
    p.write_bytes(b"dummy")
    
    with pytest.raises(ScannedPDFException):
        extract_pdf_pages(p)
