import httpx
from fastapi import HTTPException
from app.core.input_parser import _is_ssrf_target
from urllib.parse import urlparse

USER_AGENT = "llmstxt-generator/0.1 (+https://github.com/llmstxt-generator)"

CRAWLER_LIMITS = httpx.Limits(max_connections=20, max_keepalive_connections=10)


def make_crawler_client() -> httpx.AsyncClient:
    """Return a shared async httpx client configured for safe web crawling."""
    return httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*"},
        timeout=15.0,
        follow_redirects=True,
        max_redirects=5,
        limits=CRAWLER_LIMITS,
    )


def validate_url(url: str) -> str:
    """
    Validate a URL is safe to fetch (not SSRF target).
    Returns the normalised URL or raises HTTPException.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise HTTPException(400, f"Unsupported URL scheme: {parsed.scheme!r}")
    host = parsed.netloc.lower().split(":")[0]
    if _is_ssrf_target(host):
        raise HTTPException(400, f"URL targets a private/internal address and cannot be fetched.")
    return url
