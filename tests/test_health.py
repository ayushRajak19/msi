from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check_succeeds():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "whalexy-ai-service"
    assert data["qdrant"] == "connected"
    assert data["database"] == "connected"
    assert data["groq_configured"] is True
