import logging
import re
import httpx
import trafilatura
from bs4 import BeautifulSoup
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

MAX_PAGE_SIZE = 2 * 1024 * 1024  # 2MB — skip massive pages


async def extract_page(url: str, client: httpx.AsyncClient, prefetched_title: str | None = None) -> dict | None:
    """
    Fetch a page and extract:
      - title (og:title > <title> > prefetched_title)
      - description (og:description > meta description > first paragraph)
      - body (trafilatura main content extraction)
      - slug (URL path → slug)

    Returns None if the page cannot be fetched or parsed.
    """
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return None
        content_type = resp.headers.get("content-type", "")
        if "text/html" not in content_type and "application/xhtml" not in content_type:
            return None
        if len(resp.content) > MAX_PAGE_SIZE:
            logger.debug("Skipping oversized page: %s", url)
            return None
        html = resp.text
    except Exception as e:
        logger.debug("Failed to fetch %s: %s", url, e)
        return None

    return _parse_html(html, url, prefetched_title)


def _parse_html(html: str, url: str, prefetched_title: str | None) -> dict:
    soup = BeautifulSoup(html, "html.parser")

    title = (
        _og_tag(soup, "og:title")
        or _og_tag(soup, "twitter:title")
        or _tag_text(soup, "title")
        or prefetched_title
        or _url_to_title(url)
    )

    description = (
        _og_tag(soup, "og:description")
        or _og_tag(soup, "twitter:description")
        or _meta_name(soup, "description")
        or _first_paragraph(soup)
    )

    body = _extract_body(html, url)

    return {
        "title": _clean(title),
        "description": _clean(description),
        "body": body,
        "slug": _url_to_slug(url),
        "url": url,
    }


# ── Extraction helpers ────────────────────────────────────────────────────────

def _og_tag(soup: BeautifulSoup, property_name: str) -> str | None:
    tag = soup.find("meta", property=property_name)
    if not tag:
        tag = soup.find("meta", attrs={"name": property_name})
    return tag.get("content", "").strip() if tag else None


def _meta_name(soup: BeautifulSoup, name: str) -> str | None:
    tag = soup.find("meta", attrs={"name": name})
    return tag.get("content", "").strip() if tag else None


def _tag_text(soup: BeautifulSoup, tag_name: str) -> str | None:
    tag = soup.find(tag_name)
    return tag.get_text(strip=True) if tag else None


def _first_paragraph(soup: BeautifulSoup) -> str | None:
    """Find the first meaningful paragraph in the page body."""
    # Try main content areas first
    for selector in ["main", "article", '[role="main"]', ".content", "#content", ".docs-content"]:
        container = soup.select_one(selector)
        if container:
            p = container.find("p")
            if p:
                text = p.get_text(strip=True)
                if len(text) > 20:
                    return text[:200]

    # Fallback: any paragraph in body
    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if len(text) > 30:
            return text[:200]
    return None


def _extract_body(html: str, url: str) -> str:
    """Use trafilatura for clean main-content extraction."""
    try:
        result = trafilatura.extract(
            html,
            url=url,
            include_links=False,
            include_images=False,
            include_tables=False,
            no_fallback=False,
            favor_recall=True,
        )
        return result or ""
    except Exception:
        return ""


def _url_to_slug(url: str) -> str:
    """Convert URL to a clean slug."""
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    path = re.sub(r"\.(html?|php|aspx?)$", "", path, flags=re.IGNORECASE)
    path = re.sub(r"/index$", "", path, flags=re.IGNORECASE)
    return path or "/"


def _url_to_title(url: str) -> str:
    """Last resort: derive a title from the URL path."""
    slug = _url_to_slug(url)
    name = slug.split("/")[-1] or "Home"
    return name.replace("-", " ").replace("_", " ").title()


def _clean(value) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()
