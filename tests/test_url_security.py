import pytest
import httpx
from unittest.mock import patch, MagicMock
from app.utils.urls import validate_and_resolve_url
from app.core.exceptions import DisallowedDomainException, SSRFAttemptException, InvalidURLException
from app.ingestion.url_loader import fetch_url_content

ALLOWED_DOMAINS = ["developers.facebook.com", "whalexy.com", "www.whalexy.com"]

def test_allowed_domain_succeeds():
    with patch("socket.getaddrinfo") as mock_dns:
        mock_dns.return_value = [(None, None, None, None, ("8.8.8.8", 80))]
        ip = validate_and_resolve_url("https://developers.facebook.com/docs", ALLOWED_DOMAINS)
        assert ip == "8.8.8.8"

def test_disallowed_domain_rejected():
    with pytest.raises(DisallowedDomainException):
        validate_and_resolve_url("https://malicious-facebook.com", ALLOWED_DOMAINS)

def test_localhost_rejected():
    with pytest.raises(SSRFAttemptException):
        with patch("socket.getaddrinfo") as mock_dns:
            mock_dns.return_value = [(None, None, None, None, ("127.0.0.1", 80))]
            validate_and_resolve_url("https://developers.facebook.com", ALLOWED_DOMAINS)

def test_private_ip_rejected():
    private_ips = ["192.168.0.1", "10.10.10.10", "172.16.5.5", "169.254.1.1"]
    for ip in private_ips:
        with pytest.raises(SSRFAttemptException):
            with patch("socket.getaddrinfo") as mock_dns:
                mock_dns.return_value = [(None, None, None, None, (ip, 80))]
                validate_and_resolve_url("https://developers.facebook.com", ALLOWED_DOMAINS)

@pytest.mark.asyncio
@patch("app.ingestion.url_loader.validate_and_resolve_url")
@patch("httpx.AsyncClient.stream")
async def test_redirect_to_private_ip_rejected(mock_stream, mock_validate):
    mock_response = MagicMock()
    mock_response.status_code = 302
    mock_response.headers = {"Location": "https://developers.facebook.com/malicious"}
    mock_response.url = httpx.URL("https://developers.facebook.com/start")
    
    mock_stream.return_value.__aenter__.return_value = mock_response
    
    mock_validate.side_effect = [None, SSRFAttemptException("SSRF threat detected")]
    
    with pytest.raises(SSRFAttemptException):
        await fetch_url_content("https://developers.facebook.com/start", ALLOWED_DOMAINS)
