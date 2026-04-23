import asyncio
import logging
from fastapi import HTTPException
from app.core.input_parser import parse_input
from app.core.crawler.http_client import make_crawler_client, validate_url
from app.core.crawler.llmstxt_detector import detect_existing_llmstxt
from app.core.crawler.sitemap_parser import get_urls_from_sitemap
from app.core.crawler.homepage_crawler import crawl_from_homepage
from app.core.crawler.page_extractor import extract_page
from app.core.crawler.playwright_crawler import crawl_with_playwright, PLAYWRIGHT_ENABLED
from app.models.schemas import CrawlResponse, CrawlPage, CrawlSource, InputType

logger = logging.getLogger(__name__)

MAX_CONCURRENT_FETCHES = 5   # be polite to servers
MAX_PAGES = 200


async def crawl_site(url: str) -> CrawlResponse:
    detected = parse_input(url)

    if detected.input_type != InputType.SITE_URL:
        raise HTTPException(400, "URL is a Git repository. Use /api/ingest for Git repos.")

    site_url = validate_url(detected.site_url)
    base_url = _base_url(site_url)

    async with make_crawler_client() as client:

        # ── Step 1: Check for existing llms.txt ──────────────────────────────
        existing = await detect_existing_llmstxt(base_url, client)
        if existing:
            pages = _parse_existing_llmstxt(existing.get("llms_txt", "") or existing.get("llms_full_txt", ""))
            return CrawlResponse(
                site_url=base_url,
                source=CrawlSource.EXISTING_LLMSTXT,
                total_pages=len(pages),
                pages=pages,
                existing_llms_txt=existing.get("llms_txt"),
                existing_llms_full_txt=existing.get("llms_full_txt"),
            )

        # ── Step 2: Sitemap ───────────────────────────────────────────────────
        sitemap_entries = await get_urls_from_sitemap(base_url, client)

        if sitemap_entries:
            pages = await _fetch_pages(sitemap_entries, client)
            return CrawlResponse(
                site_url=base_url,
                source=CrawlSource.SITEMAP,
                total_pages=len(pages),
                pages=pages,
            )

        # ── Step 3: Homepage crawl fallback ───────────────────────────────────
        discovered_urls = await crawl_from_homepage(base_url, client)

        # ── Step 4: Playwright fallback for JavaScript-heavy sites ────────────
        if not discovered_urls and PLAYWRIGHT_ENABLED:
            logger.info("Homepage crawl found nothing; retrying with Playwright for %s", base_url)
            discovered_urls = await crawl_with_playwright(base_url)

        if not discovered_urls:
            hint = " Set ENABLE_PLAYWRIGHT=true to enable the JavaScript fallback." if not PLAYWRIGHT_ENABLED else ""
            raise HTTPException(404, f"No pages found. The site may require JavaScript rendering.{hint}")

        entries = [{"url": u, "title": None} for u in discovered_urls]
        pages = await _fetch_pages(entries, client)

        return CrawlResponse(
            site_url=base_url,
            source=CrawlSource.HOMEPAGE_CRAWL,
            total_pages=len(pages),
            pages=pages,
        )


async def _fetch_pages(entries: list[dict], client) -> list[CrawlPage]:
    """Fetch and extract content for each URL entry concurrently."""
    sem = asyncio.Semaphore(MAX_CONCURRENT_FETCHES)
    capped = entries[:MAX_PAGES]

    async def fetch_one(entry: dict) -> CrawlPage | None:
        async with sem:
            result = await extract_page(
                entry["url"],
                client,
                prefetched_title=entry.get("title"),
            )
            if not result:
                return None
            return CrawlPage(
                title=result["title"],
                description=result["description"],
                slug=result["slug"],
                url=result["url"],
                body=result["body"],
            )

    results = await asyncio.gather(*[fetch_one(e) for e in capped], return_exceptions=True)
    pages = [r for r in results if isinstance(r, CrawlPage)]
    return _deduplicate_descriptions(pages)


def _deduplicate_descriptions(pages: list[CrawlPage]) -> list[CrawlPage]:
    """
    If the same description appears on the majority of pages (>50%), it's a site-level
    og:description applied to every page — not page-specific. Clear those duplicates.
    """
    if len(pages) < 3:
        return pages
    from collections import Counter
    counts = Counter(p.description for p in pages if p.description)
    threshold = max(3, len(pages) * 0.5)
    global_descs = {desc for desc, count in counts.items() if count >= threshold}
    if not global_descs:
        return pages
    return [
        CrawlPage(
            title=p.title,
            description="" if p.description in global_descs else p.description,
            slug=p.slug,
            url=p.url,
            body=p.body,
        )
        for p in pages
    ]


def _base_url(url: str) -> str:
    """Strip path/query from URL — keep scheme + host only."""
    from urllib.parse import urlparse
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def _parse_existing_llmstxt(content: str) -> list[CrawlPage]:
    """
    Parse an existing llms.txt into CrawlPage objects.
    Extracts markdown link lines: - [Title](url): description
    """
    import re
    pages = []
    pattern = re.compile(r"^-\s+\[([^\]]+)\]\(([^)]+)\)(?::\s*(.*))?$")
    for line in content.splitlines():
        m = pattern.match(line.strip())
        if m:
            title, url, description = m.group(1), m.group(2), m.group(3) or ""
            from urllib.parse import urlparse
            slug = urlparse(url).path.rstrip("/") or "/"
            pages.append(CrawlPage(
                title=title.strip(),
                description=description.strip(),
                slug=slug,
                url=url.strip(),
                body="",
            ))
    return pages
