"""
Phase 4 tests — llms.txt and llms-full.txt builder.
Run with: python test_phase4.py
No network required for unit tests.
"""

from app.core.builder.llmstxt_builder import (
    build_llms_txt, build_llms_full_txt, BuildInput, _infer_section, _format_description
)
from app.models.schemas import Page, CrawlPage

PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"

results = []


def check(label: str, condition: bool):
    status = PASS if condition else FAIL
    print(f"{status}  {label}")
    results.append(condition)


# ── Section inference ─────────────────────────────────────────────────────────

print("\n── Section inference ──────────────────────────────────────\n")

check("Root slug → Overview",                  _infer_section("/") == "Overview")
check("Empty slug → Overview",                 _infer_section("") == "Overview")
check("docs/guide/intro → Guide",              _infer_section("docs/guide/intro") == "Guide")
check("docs/api/reference → Api",              _infer_section("docs/api/reference") == "Api")
check("guide/page → Guide",                    _infer_section("guide/page") == "Guide")
check("getting-started → Getting Started",     _infer_section("getting-started") == "Getting Started")
check("src/content/docs/tutorial → Tutorial",  _infer_section("src/content/docs/tutorial") == "Tutorial")
check("docs/index → Docs",                     _infer_section("docs/index") == "Docs")


# ── Description formatter ─────────────────────────────────────────────────────

print("\n── Description formatter ───────────────────────────────────\n")

check("Short desc unchanged",         _format_description("Short.") == "Short.")
check("Empty desc → empty string",    _format_description("") == "")
check("None → empty string",          _format_description(None) == "")
check("Long desc truncated at 120",   len(_format_description("x" * 200)) <= 120)
check("Truncated desc ends with ...", _format_description("x" * 200).endswith("..."))
check("Whitespace normalised",        _format_description("hello   world") == "hello world")


# ── llms.txt output format ────────────────────────────────────────────────────

print("\n── llms.txt format ─────────────────────────────────────────\n")

pages = [
    Page(title="Getting Started", description="Learn the basics.", slug="docs/guide/getting-started", file_path="docs/guide/getting-started.md", body="Full body here."),
    Page(title="API Reference",   description="Complete API docs.", slug="docs/api/reference",         file_path="docs/api/reference.md",         body="API body."),
    Page(title="Configuration",   description="",                  slug="docs/guide/configuration",   file_path="docs/guide/configuration.md",   body=""),
    Page(title="Home",            description="Welcome.",          slug="",                            file_path="index.md",                      body=""),
]

inp = BuildInput(
    site_name="My Docs",
    site_description="Great documentation for everything.",
    pages=pages,
    base_url="https://example.com",
)

out = build_llms_txt(inp)

check("Starts with # site name",              out.startswith("# My Docs"))
check("Contains > description",               "> Great documentation" in out)
check("Contains ## section header",           "## Guide" in out or "## Api" in out)
check("Contains link line format",            "- [Getting Started](" in out)
check("URL includes base_url",                "https://example.com" in out)
check("Description appended after colon",     "): Learn the basics." in out)
check("Empty description — no colon",         "- [Configuration](https://example.com/docs/guide/configuration)\n" in out)
check("Ends with newline",                     out.endswith("\n"))
check("No body content in llms.txt",          "Full body here." not in out)


# ── llms-full.txt output format ───────────────────────────────────────────────

print("\n── llms-full.txt format ────────────────────────────────────\n")

full = build_llms_full_txt(inp)

check("Contains # site name",                 full.startswith("# My Docs"))
check("Contains body content",                "Full body here." in full)
check("API body present",                     "API body." in full)
check("Empty body pages have no blank block", full.count("Full body here.") == 1)
check("llms-full.txt longer than llms.txt",   len(full) > len(out))


# ── CrawlPage (site URL pages) ────────────────────────────────────────────────

print("\n── CrawlPage (site URL) ────────────────────────────────────\n")

crawl_pages = [
    CrawlPage(title="Home",         description="Welcome to FastAPI.", slug="/",          url="https://fastapi.tiangolo.com/",          body="FastAPI body."),
    CrawlPage(title="Tutorial",     description="Build your first app.", slug="/tutorial", url="https://fastapi.tiangolo.com/tutorial",  body="Tutorial body."),
    CrawlPage(title="Advanced",     description="Advanced usage.",      slug="/advanced",  url="https://fastapi.tiangolo.com/advanced",  body=""),
]

crawl_inp = BuildInput(
    site_name="FastAPI",
    site_description="Modern web framework.",
    pages=crawl_pages,
    base_url="https://fastapi.tiangolo.com",
)

crawl_out = build_llms_txt(crawl_inp)
check("CrawlPage uses .url directly",         "https://fastapi.tiangolo.com/" in crawl_out)
check("CrawlPage title in output",            "- [Home](" in crawl_out)

crawl_full = build_llms_full_txt(crawl_inp)
check("CrawlPage body in full output",        "FastAPI body." in crawl_full)
check("Empty body not added",                 crawl_full.count("Advanced body") == 0)


# ── Edge cases ────────────────────────────────────────────────────────────────

print("\n── Edge cases ──────────────────────────────────────────────\n")

# No pages
empty_inp = BuildInput(site_name="Empty", site_description="", pages=[], base_url="")
check("Empty pages → valid output",           build_llms_txt(empty_inp).startswith("# Empty"))

# Special chars in title
special = [Page(title='Title with "quotes" & <tags>', description="Desc.", slug="page", file_path="page.md", body="")]
special_inp = BuildInput(site_name="Test", site_description="", pages=special, base_url="https://x.com")
special_out = build_llms_txt(special_inp)
check("Special chars in title preserved",     'Title with "quotes"' in special_out)

# Single page, no description, no base_url
solo = [Page(title="Solo", description="", slug="solo", file_path="solo.md", body="")]
solo_inp = BuildInput(site_name="Solo Site", site_description="", pages=solo, base_url="")
solo_out = build_llms_txt(solo_inp)
check("No base_url → slug used as URL",       "- [Solo](solo)" in solo_out)


print("\n───────────────────────────────────────────────────────────")
passed = sum(results)
total  = len(results)
color  = "\033[92m" if passed == total else "\033[91m"
print(f"{color}{passed}/{total} tests passed\033[0m\n")
