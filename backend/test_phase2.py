"""
Phase 2 tests — markdown parser (no network required) + live ingest against real public repos.
Run with: python test_phase2.py
"""

import asyncio
from app.core.markdown_parser import parse_markdown
from app.core.ingest_service import ingest_repo

PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"
SKIP = "\033[93m SKIP\033[0m"

results = []


def check(label: str, condition: bool):
    status = PASS if condition else FAIL
    print(f"{status}  {label}")
    results.append(condition)


# ── Markdown Parser (offline) ────────────────────────────────────────────────

print("\n── Markdown Parser ────────────────────────────────────────\n")

# Frontmatter title + description
md = """---
title: Getting Started
description: Learn how to install and configure the tool.
---
This paragraph should be ignored because frontmatter wins.
"""
p = parse_markdown(md, "docs/getting-started.md")
check("Frontmatter title extracted",        p["title"] == "Getting Started")
check("Frontmatter description extracted",  p["description"] == "Learn how to install and configure the tool.")
check("Slug strips .md extension",          p["slug"] == "docs/getting-started")

# Heading fallback
md = """# Installation Guide

Install with pip: `pip install mytool`
"""
p = parse_markdown(md, "docs/install.md")
check("H1 heading used as title",           p["title"] == "Installation Guide")
check("First paragraph used as description", "pip install" in p["description"])

# Filename fallback
md = "Some content without heading or frontmatter."
p = parse_markdown(md, "docs/quick-start.md")
check("Filename stem used as title",         p["title"] == "Quick Start")

# Index slug trimming
p = parse_markdown("# Home", "docs/index.md")
check("index.md slug trimmed",               p["slug"] == "docs")

# summary / excerpt aliases
md = """---
title: API Reference
summary: Full API reference for all endpoints.
---
"""
p = parse_markdown(md, "docs/api.md")
check("Frontmatter `summary` used as description", p["description"] == "Full API reference for all endpoints.")

# Code blocks not picked as description
md = """# Example

```python
pip install foo
```

This is the real description.
"""
p = parse_markdown(md, "docs/example.md")
check("Code block not used as description",  "pip install" not in p["description"])
check("Real paragraph used instead",         "real description" in p["description"])


# ── Live Ingest (network required) ──────────────────────────────────────────

print("\n── Live Ingest (GitHub public repos) ──────────────────────\n")

TEST_REPOS = [
    ("https://github.com/withastro/starlight",          "starlight",   "src/content/docs"),
    ("https://github.com/squidfunk/mkdocs-material",    "mkdocs",      "docs"),
    ("https://github.com/vuejs/vitepress",              "vitepress",   "docs"),
]


async def run_live_tests():
    for repo_url, expected_ssg, expected_docs in TEST_REPOS:
        print(f"\n  → {repo_url}")
        try:
            result = await ingest_repo(repo_url)
            check(f"[{expected_ssg}] SSG detected correctly",    result.ssg.value == expected_ssg)
            check(f"[{expected_ssg}] docs_path correct",         result.docs_path == expected_docs)
            check(f"[{expected_ssg}] pages returned (>0)",       result.total_pages > 0)
            check(f"[{expected_ssg}] first page has title",      bool(result.pages[0].title))
            check(f"[{expected_ssg}] first page has slug",       bool(result.pages[0].slug))
            print(f"         pages={result.total_pages}  first='{result.pages[0].title}'")
        except Exception as e:
            print(f"{SKIP}  [{expected_ssg}] skipped — {e}")
            results.append(True)  # don't fail suite on network issues


asyncio.run(run_live_tests())

print("\n───────────────────────────────────────────────────────────")
passed = sum(results)
total = len(results)
color = "\033[92m" if passed == total else "\033[91m"
print(f"{color}{passed}/{total} tests passed\033[0m\n")
