import httpx
import trafilatura
from bs4 import BeautifulSoup
from typing import Dict, Any, List
from app.utils.urls import validate_and_resolve_url
from app.core.exceptions import URLTimeoutException, ExtractionFailureException, SSRFAttemptException
from app.core.logging import get_logger

logger = get_logger("url_loader")

async def fetch_url_content(url: str, allowed_domains: List[str], timeout: int = 20, max_size_mb: int = 5) -> str:
    current_url = url
    redirect_limit = 5
    redirect_count = 0
    max_bytes = max_size_mb * 1024 * 1024
    
    async with httpx.AsyncClient(follow_redirects=False) as client:
        while True:
            validate_and_resolve_url(current_url, allowed_domains)
            logger.info(f"Fetching URL: {current_url}")
            
            try:
                async with client.stream("GET", current_url, timeout=timeout) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        redirect_count += 1
                        if redirect_count > redirect_limit:
                            raise SSRFAttemptException(f"Redirect limit exceeded ({redirect_limit})")
                        
                        location = response.headers.get("Location")
                        if not location:
                            raise ExtractionFailureException("Redirect response missing Location header.")
                        
                        current_url = str(response.url.join(location))
                        continue
                        
                    if response.status_code != 200:
                        raise ExtractionFailureException(f"HTTP request failed with status code {response.status_code}")
                        
                    content_bytes = bytearray()
                    async for chunk in response.aiter_bytes():
                        content_bytes.extend(chunk)
                        if len(content_bytes) > max_bytes:
                            raise ExtractionFailureException(f"URL content size exceeded limit of {max_size_mb} MB")
                            
                    return content_bytes.decode("utf-8", errors="replace")
                    
            except httpx.TimeoutException:
                raise URLTimeoutException(f"Request to {current_url} timed out after {timeout} seconds.")
            except httpx.RequestError as e:
                raise ExtractionFailureException(f"HTTP request failed: {str(e)}")

def clean_html_content(html_content: str) -> Dict[str, Any]:
    soup = BeautifulSoup(html_content, "lxml")
    
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    
    # Remove unwanted tags
    unwanted_tags = [
        "nav", "header", "footer", "aside", "script", "style", 
        "iframe", "noscript", "svg", "form", "button", "input"
    ]
    for tag in unwanted_tags:
        for element in soup.find_all(tag):
            element.decompose()
            
    # Remove cookie banners, popup menus, repeated footer elements, etc.
    unwanted_selectors = [
        '[class*="cookie"]', '[id*="cookie"]',
        '[class*="banner"]', '[id*="banner"]',
        '[class*="menu"]', '[id*="menu"]',
        '[class*="nav"]', '[id*="nav"]',
        '[class*="footer"]', '[id*="footer"]',
        '[class*="header"]', '[id*="header"]',
        '[class*="popup"]', '[id*="popup"]'
    ]
    for selector in unwanted_selectors:
        try:
            for element in soup.select(selector):
                element.decompose()
        except Exception:
            pass
            
    extracted_text = trafilatura.extract(
        html_content, 
        include_links=False, 
        include_images=False,
        include_tables=True,
        output_format="markdown"
    )
    
    if not extracted_text:
        lines = []
        for element in soup.find_all(["h1", "h2", "h3", "p", "ul", "ol", "table", "pre", "code"]):
            text = element.get_text().strip()
            if not text:
                continue
            if element.name in ["h1", "h2", "h3"]:
                prefix = "#" * int(element.name[1])
                lines.append(f"\n{prefix} {text}\n")
            elif element.name == "p":
                lines.append(text)
            elif element.name in ["ul", "ol"]:
                for li in element.find_all("li"):
                    li_text = li.get_text().strip()
                    if li_text:
                        lines.append(f"* {li_text}")
            elif element.name == "table":
                rows = []
                for tr in element.find_all("tr"):
                    cells = [td.get_text().strip() for td in tr.find_all(["td", "th"])]
                    if any(cells):
                        rows.append(" | ".join(cells))
                if rows:
                    lines.append("\n" + "\n".join(rows) + "\n")
            elif element.name in ["pre", "code"]:
                lines.append(f"\n```\n{text}\n```\n")
        extracted_text = "\n\n".join(lines)
        
    if not extracted_text or len(extracted_text.strip()) < 50:
        raise ExtractionFailureException("Could not extract any useful documentation content from this page.")
        
    return {
        "title": title or "Meta Documentation page",
        "content": extracted_text.strip()
    }
