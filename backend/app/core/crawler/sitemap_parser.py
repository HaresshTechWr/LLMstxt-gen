import logging
import httpx
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

MAX_SITEMAP_URLS = 500


async def get_urls_from_sitemap(base_url: str, client: httpx.AsyncClient) -> list[dict]:
    """
    Try to extract URLs from sitemap.xml.
    Falls back to robots.txt Sitemap directive if needed.

    Returns list of dicts: [{ "url": str, "title": str | None }]
    """
    base = base_url.rstrip("/")

    # 1. Try /sitemap.xml directly
    sitemap_url = f"{base}/sitemap.xml"
    urls = await _parse_sitemap(sitemap_url, base, client)

    # 2. Try robots.txt for Sitemap directive
    if not urls:
        sitemap_url = await _get_sitemap_from_robots(base, client)
        if sitemap_url:
            urls = await _parse_sitemap(sitemap_url, base, client)

    # 3. Try /sitemap_index.xml
    if not urls:
        sitemap_url = f"{base}/sitemap_index.xml"
        urls = await _parse_sitemap(sitemap_url, base, client)

    logger.info("Sitemap found %d URLs for %s", len(urls), base_url)
    return urls[:MAX_SITEMAP_URLS]


async def _parse_sitemap(url: str, base_url: str, client: httpx.AsyncClient) -> list[dict]:
    """Parse a single sitemap (regular or index) and return URL entries."""
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return []
        content_type = resp.headers.get("content-type", "")
        text = resp.text
    except Exception as e:
        logger.debug("Sitemap fetch failed %s: %s", url, e)
        return []

    if not text.strip():
        return []

    try:
        soup = BeautifulSoup(text, "xml")
    except Exception:
        try:
            soup = BeautifulSoup(text, "html.parser")
        except Exception:
            return []

    # Sitemap index — recurse into sub-sitemaps
    sitemapindex = soup.find("sitemapindex")
    if sitemapindex:
        results = []
        sub_locs = [loc.get_text(strip=True) for loc in sitemapindex.find_all("loc")]
        for sub_url in sub_locs[:20]:  # cap sub-sitemaps to avoid infinite recursion
            sub_results = await _parse_sitemap(sub_url, base_url, client)
            results.extend(sub_results)
            if len(results) >= MAX_SITEMAP_URLS:
                break
        return results

    # Regular urlset sitemap
    urlset = soup.find("urlset")
    if not urlset:
        return []

    base_domain = urlparse(base_url).netloc
    results = []

    for url_tag in urlset.find_all("url"):
        loc = url_tag.find("loc")
        if not loc:
            continue
        page_url = loc.get_text(strip=True)

        # Only include pages from the same domain
        if urlparse(page_url).netloc != base_domain:
            continue

        # Some sitemaps include news:title or image:title
        title_tag = url_tag.find("news:title") or url_tag.find("title")
        title = title_tag.get_text(strip=True) if title_tag else None

        results.append({"url": page_url, "title": title})

    return results


async def _get_sitemap_from_robots(base_url: str, client: httpx.AsyncClient) -> str | None:
    """Parse robots.txt and return the Sitemap directive URL if present."""
    try:
        resp = await client.get(f"{base_url}/robots.txt")
        if resp.status_code != 200:
            return None
        for line in resp.text.splitlines():
            if line.lower().startswith("sitemap:"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return None
