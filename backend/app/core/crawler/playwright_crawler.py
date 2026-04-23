"""
Playwright-based fallback crawler for JavaScript-rendered documentation sites.

Only used when:
  - The standard HTTP homepage crawl finds 0 pages
  - ENABLE_PLAYWRIGHT=true is set in the environment

Requires: pip install playwright && playwright install chromium
"""
import logging
import os
from urllib.parse import urlparse, urljoin

logger = logging.getLogger(__name__)

PLAYWRIGHT_ENABLED = os.getenv("ENABLE_PLAYWRIGHT", "").lower() == "true"

MAX_PAGES = 200
# Wait for the network to be mostly idle before extracting links
_WAIT_UNTIL = "networkidle"
_TIMEOUT_MS = 20_000


async def crawl_with_playwright(base_url: str) -> list[str]:
    """
    Launch a headless Chromium browser, load `base_url`, and extract internal nav links.
    Returns a list of unique same-domain URLs discovered (same contract as homepage_crawler).
    """
    if not PLAYWRIGHT_ENABLED:
        return []

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning(
            "Playwright is not installed. "
            "Run: pip install playwright && playwright install chromium"
        )
        return []

    base_domain = urlparse(base_url).netloc
    discovered: list[str] = []
    seen: set[str] = {base_url}

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        page = await browser.new_page()
        page.set_default_timeout(_TIMEOUT_MS)

        try:
            await page.goto(base_url, wait_until=_WAIT_UNTIL)
            links = await _extract_links(page, base_url, base_domain)
            queue = [l for l in links if l not in seen]
            seen.update(queue)
            discovered.extend(queue)

            # Follow the first batch one level deeper
            for url in discovered[:30]:
                if len(discovered) >= MAX_PAGES:
                    break
                try:
                    await page.goto(url, wait_until=_WAIT_UNTIL)
                    extra = await _extract_links(page, url, base_domain)
                    for link in extra:
                        if link not in seen and len(discovered) < MAX_PAGES:
                            seen.add(link)
                            discovered.append(link)
                except Exception as e:
                    logger.debug("Playwright: failed to crawl %s: %s", url, e)
        except Exception as e:
            logger.warning("Playwright: homepage load failed for %s: %s", base_url, e)
        finally:
            await browser.close()

    logger.info("Playwright crawler found %d URLs for %s", len(discovered), base_url)
    return discovered


async def _extract_links(page, current_url: str, base_domain: str) -> list[str]:
    """Extract and normalise all internal links from the current page DOM."""
    hrefs: list[str] = await page.eval_on_selector_all(
        "a[href]",
        "els => els.map(e => e.getAttribute('href'))",
    )
    links: list[str] = []
    seen_local: set[str] = set()

    for href in hrefs:
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absolute = urljoin(current_url, href)
        normalised = _normalise(absolute)
        if _is_same_domain(normalised, base_domain) and normalised not in seen_local:
            seen_local.add(normalised)
            links.append(normalised)

    return links


def _normalise(url: str) -> str:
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
