import hmac
import ipaddress
import socket
import time
from urllib.parse import urlsplit, urlunsplit

import httpx


def check_url(url: str) -> str:
    """SSRF guard. Returns the one checked address that may be connected to."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or "@" in parts.netloc:
        raise ValueError("https URL required")
    found = [ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(parts.hostname, parts.port or 443)]
    if not found or any(not a.is_global or a.is_multicast for a in found):
        raise ValueError("address is not public")
    return str(found[0])

def sign(secret: str, stamp: str, body: bytes) -> str:
    return hmac.new(secret.encode(), stamp.encode() + b"." + body, "sha256").hexdigest()

def verify(secret: str, stamp: str, signature: str, body: bytes, tolerance: int = 300) -> bool:
    """For routes that receive webhooks signed this way."""
    if not stamp.isdecimal() or abs(time.time() - int(stamp)) > tolerance:
        return False
    return hmac.compare_digest(sign(secret, stamp, body).encode(), signature.encode())

def post(url: str, secret: str, body: bytes) -> None:
    address, parts = check_url(url), urlsplit(url)
    host = f"[{address}]" if ":" in address else address
    netloc = f"{host}:{parts.port}" if parts.port else host
    stamp = str(int(time.time()))
    headers = {"Host": parts.netloc, "Content-Type": "application/json",
               "X-Timestamp": stamp, "X-Signature": sign(secret, stamp, body)}
    # Connect to the checked address (no second DNS lookup); TLS still verifies the hostname.
    with httpx.Client(trust_env=False, timeout=5) as client:
        client.post(urlunsplit(parts._replace(netloc=netloc)), content=body, headers=headers,
                    extensions={"sni_hostname": parts.hostname}).raise_for_status()
