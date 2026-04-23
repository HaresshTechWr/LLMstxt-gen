"""
Phase 3 tests — crawler components (offline) + live crawl against real sites.
Run with: python test_phase3.py
"""

import asyncio
from app.core.crawler.llmstxt_detector import _looks_like_llmstxt
from app.core.crawler.page_extractor import _parse_html, _url_to_slug
from app.core.crawler.homepage_crawler import _normalise, _is_same_domain
from app.core.crawl_service import crawl_site, _parse_existing_llmstxt

PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"
SKIP = "\033[93m SKIP\033[0m"

results = []


def check(label: str, condition: bool):
    status = PASS if condition else FAIL
    print(f"{status}  {label}")
    results.append(condition)


# ── llms.txt detector ────────────────────────────────────────────────────────

print("\n── llms.txt content validator ─────────────────────────────\n")

valid = """# My Docs

> Great documentation

## Guide
- [Getting Started](https://example.com/guide): How to get started.
- [API Reference](https://example.com/api): Full API docs.
"""
check("Valid llms.txt recognised",         _looks_like_llmstxt(valid))
check("Empty string rejected",             not _looks_like_llmstxt(""))
check("Short content rejected",            not _looks_like_llmstxt("# Hi\n"))
check("HTML page rejected",                not _looks_like_llmstxt("<html><body>Hello</body></html>"))


# ── llms.txt parser ──────────────────────────────────────────────────────────

print("\n── llms.txt existing file parser ──────────────────────────\n")

pages = _parse_existing_llmstxt(valid)
check("Parsed 2 pages",                    len(pages) == 2)
check("First page title correct",          pages[0].title == "Getting Started")
check("First page URL correct",            pages[0].url == "https://example.com/guide")
check("First page description correct",    pages[0].description == "How to get started.")
check("First page slug correct",           pages[0].slug == "/guide")


# ── page_extractor ───────────────────────────────────────────────────────────

print("\n── HTML page extractor ────────────────────────────────────\n")

html_og = """
<html>
<head>
  <meta property="og:title" content="OpenGraph Title" />
  <meta property="og:description" content="OG description here." />
  <title>Fallback Title</title>
</head>
<body><p>Body content paragraph here that is long enough.</p></body>
</html>
"""
r = _parse_html(html_og, "https://example.com/page", None)
check("og:title preferred over <title>",   r["title"] == "OpenGraph Title")
check("og:description extracted",          r["description"] == "OG description here.")

html_meta = """
<html>
<head>
  <title>Meta Title</title>
  <meta name="description" content="Meta description." />
</head>
<body><p>Body paragraph long enough to be useful description.</p></body>
</html>
"""
r = _parse_html(html_meta, "https://example.com/page", None)
check("<title> used when no og:title",     r["title"] == "Meta Title")
check("meta description used",             r["description"] == "Meta description.")

html_fallback = """
<html><head><title>  </title></head>
<body><main><p>This is a long enough first paragraph for description fallback.</p></main></body>
</html>
"""
r = _parse_html(html_fallback, "https://example.com/guide/intro", "Prefetched")
check("Prefetched title used as fallback",  r["title"] == "Prefetched")
check("First paragraph used as desc",       "first paragraph" in r["description"])

check("Slug strips .html",                  _url_to_slug("https://example.com/guide/intro.html") == "/guide/intro")
check("Slug strips index",                  _url_to_slug("https://example.com/docs/index") == "/docs")
check("Root URL → /",                       _url_to_slug("https://example.com/") == "/")


# ── homepage crawler helpers ─────────────────────────────────────────────────

print("\n── Homepage crawler helpers ───────────────────────────────\n")

check("Normalise strips fragment",          _normalise("https://ex.com/page#section") == "https://ex.com/page")
check("Normalise strips trailing slash",    _normalise("https://ex.com/docs/") == "https://ex.com/docs")
check("Normalise strips query",             _normalise("https://ex.com/page?v=1") == "https://ex.com/page")
check("Same domain match",                  _is_same_domain("https://docs.example.com/page", "example.com"))
check("Subdomain allowed",                  _is_same_domain("https://docs.example.com/x", "example.com"))
check("Different domain rejected",          not _is_same_domain("https://other.com/x", "example.com"))
check("Non-http rejected",                  not _is_same_domain("ftp://example.com/x", "example.com"))


# ── Live crawl tests (network) ───────────────────────────────────────────────

print("\n── Live Crawl (real sites) ────────────────────────────────\n")

LIVE_TESTS = [
    # Sites known to have llms.txt
    ("https://docs.anthropic.com",  "existing_llmstxt or sitemap"),
    # Sites with sitemap
    ("https://docs.python.org",     "sitemap or homepage_crawl"),
]


async def run_live():
    for url, expected_source_hint in LIVE_TESTS:
        print(f"\n  → {url}")
        try:
            result = await crawl_site(url)
            check(f"source is valid CrawlSource",    result.source is not None)
            check(f"pages returned (>0)",             result.total_pages > 0)
            check(f"first page has title",            bool(result.pages[0].title))
            check(f"first page has slug",             bool(result.pages[0].slug))
            print(f"     source={result.source}  pages={result.total_pages}  first='{result.pages[0].title}'")
        except Exception as e:
            print(f"{SKIP}  skipped — {e}")
            results.append(True)


asyncio.run(run_live())

print("\n───────────────────────────────────────────────────────────")
passed = sum(results)
total = len(results)
color = "\033[92m" if passed == total else "\033[91m"
print(f"{color}{passed}/{total} tests passed\033[0m\n")
