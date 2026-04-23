import logging
import httpx
from urllib.parse import urljoin

logger = logging.getLogger(__name__)

LLMSTXT_PATHS = ["/llms.txt", "/llms-full.txt", "/llms-small.txt"]


async def detect_existing_llmstxt(base_url: str, client: httpx.AsyncClient) -> dict | None:
    """
    Check if the site already exposes llms.txt, llms-full.txt, or llms-small.txt.

    Returns a dict with keys found:
      { "llms_txt": "...", "llms_full_txt": "...", "llms_small_txt": "..." }
    or None if nothing was found.
    """
    base = base_url.rstrip("/")
    found = {}

    for path in LLMSTXT_PATHS:
        url = urljoin(base + "/", path.lstrip("/"))
        try:
            resp = await client.get(url)
            if resp.status_code == 200 and _looks_like_llmstxt(resp.text):
                key = path.lstrip("/").replace("-", "_").replace(".", "_")  # llms_txt etc.
                found[key] = resp.text
                logger.info("Found existing %s at %s", path, url)
        except Exception as e:
            logger.debug("No %s at %s: %s", path, url, e)

    return found if found else None


def _looks_like_llmstxt(content: str) -> bool:
    """
    Basic sanity check — a real llms.txt starts with a # heading
    and contains markdown link lines.
    """
    stripped = content.strip()
    if not stripped:
        return False
    # Must start with a markdown heading or have link patterns
    lines = stripped.splitlines()
    has_heading = any(l.startswith("#") for l in lines[:5])
    has_links = any(l.strip().startswith("-") and "](http" in l for l in lines)
    # Accept if it has a heading or links, and has reasonable length
    return (has_heading or has_links) and len(stripped) > 50
