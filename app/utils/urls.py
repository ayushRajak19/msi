import socket
import ipaddress
from urllib.parse import urlparse
from typing import List
from app.core.exceptions import DisallowedDomainException, SSRFAttemptException, InvalidURLException

def is_ip_allowed(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
        if (ip.is_private or 
            ip.is_loopback or 
            ip.is_link_local or 
            ip.is_multicast or 
            ip.is_reserved or 
            ip.is_unspecified):
            return False
        return True
    except ValueError:
        return False

def validate_and_resolve_url(url: str, allowed_domains: List[str]) -> str:
    if not url:
        raise InvalidURLException("URL cannot be empty.")
        
    try:
        parsed = urlparse(url)
    except Exception as e:
        raise InvalidURLException(f"Malformed URL: {str(e)}")
        
    if parsed.scheme not in ("http", "https"):
        raise InvalidURLException(f"Unsupported protocol scheme: {parsed.scheme}")
        
    hostname = parsed.hostname
    if not hostname:
        raise InvalidURLException("URL must contain a valid hostname.")
        
    hostname_lower = hostname.lower().rstrip('.')
    allowed_lower = [d.lower().rstrip('.') for d in allowed_domains]
    
    domain_match = False
    for allowed in allowed_lower:
        if hostname_lower == allowed or hostname_lower.endswith("." + allowed):
            domain_match = True
            break
            
    if not domain_match:
        raise DisallowedDomainException(f"Domain '{hostname}' is not in the allowed list.")
        
    try:
        addr_info = socket.getaddrinfo(hostname, None)
        ips = {info[4][0] for info in addr_info}
    except Exception as e:
        raise SSRFAttemptException(f"Failed to resolve hostname '{hostname}': {str(e)}")
        
    if not ips:
        raise SSRFAttemptException(f"No IP addresses resolved for hostname '{hostname}'")
        
    for ip in ips:
        if not is_ip_allowed(ip):
            raise SSRFAttemptException(f"SSRF threat detected: Hostname resolved to blocked IP '{ip}'")
            
    return list(ips)[0]
