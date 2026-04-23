import logging
import re
import httpx
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

MAX_PAGES = 200

# CSS selectors for navigation containers — checked in priority order
NAV_SELECTORS = [
    "nav", "aside", '[role="navigation"]', '[role="complementary"]',
    ".sidebar", ".nav", ".navigation", ".toc", ".menu",
    "header nav", ".docs-nav", ".site-nav",
]


async def crawl_from_homepage(base_url: str, client: httpx.AsyncClient) -> list[str]:
    """
    Fallback crawler when no sitemap is available.
    Fetches the homepage, extracts nav/sidebar links, returns unique same-domain URLs.
    """
    base_domain = urlparse(base_url).netloc
    discovered: list[str] = []
    seen: set[str] = {base_url}

    # Start with homepage
    homepage_links = await _get_nav_links(base_url, base_domain, client)
    queue = [l for l in homepage_links if l not in seen]
    seen.update(queue)
    discovered.extend(queue)

    # One level deeper — follow each discovered link and collect its nav links too
    for page_url in discovered[:50]:  # only expand first 50 to avoid explosion
        if len(discovered) >= MAX_PAGES:
            break
        try:
            extra = await _get_nav_links(page_url, base_domain, client)
            for link in extra:
                if link not in seen and len(discovered) < MAX_PAGES:
                    seen.add(link)
                    discovered.append(link)
        except Exception as e:
            logger.debug("Failed to crawl %s: %s", page_url, e)

    logger.info("Homepage crawler found %d URLs for %s", len(discovered), base_url)
    return discovered


async def _get_nav_links(url: str, base_domain: str, client: httpx.AsyncClient) -> list[str]:
    """Fetch a page and extract links from nav/sidebar elements."""
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return []
        html = resp.text
    except Exception:
        return []

    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    seen_local: set[str] = set()

    # Try nav containers first; fall back to all links in the page
    containers = [soup.select_one(sel) for sel in NAV_SELECTORS if soup.select_one(sel)]
    if not containers:
        containers = [soup]  # fallback: whole page

    for container in containers:
        for a_tag in container.find_all("a", href=True):
            href = a_tag["href"].strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            absolute = urljoin(url, href)
            normalised = _normalise(absolute)
            if _is_same_domain(normalised, base_domain) and normalised not in seen_local:
                seen_local.add(normalised)
                links.append(normalised)

    return links


def _normalise(url: str) -> str:
    """Strip fragment and trailing slash for deduplication."""
    parsed = urlparse(url)
    clean = parsed._replace(fragment="", query="")
    path = clean.path.rstrip("/") or "/"
    return clean._replace(path=path).geturl()


def _is_same_domain(url: str, base_domain: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.netloc.lower()
    return host == base_domain or host.endswith("." + base_domain)
