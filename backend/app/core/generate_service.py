"""
generate_service.py
End-to-end orchestrator: given any URL, produces llms.txt + llms-full.txt.

Flow:
  1. parse_input → determine git repo or site URL
  2. If git repo  → ingest_repo → pages
     If site URL  → crawl_site  → pages
  3. build_llms_txt + build_llms_full_txt → output strings
"""

import logging
import re
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.core.input_parser import parse_input
from app.core.ingest_service import ingest_repo
from app.core.crawl_service import crawl_site
from app.core.builder.llmstxt_builder import build_llms_txt, build_llms_full_txt, BuildInput
from app.models.schemas import GenerateResponse, InputType, CrawlSource

logger = logging.getLogger(__name__)


async def generate(
    url: str,
    site_name: str | None = None,
    site_description: str | None = None,
) -> GenerateResponse:

    detected = parse_input(url)

    if detected.input_type == InputType.GIT_REPO:
        ingest_result = await ingest_repo(url)

        name = site_name or f"{detected.owner}/{detected.repo}"
        desc = site_description or ""
        base_url = _guess_site_url(detected.owner, detected.repo)

        inp = BuildInput(
            site_name=name,
            site_description=desc,
            pages=ingest_result.pages,
            base_url=base_url,
        )

        return GenerateResponse(
            site_name=name,
            site_url=base_url,
            source="git_repo",
            total_pages=ingest_result.total_pages,
            llms_txt=build_llms_txt(inp),
            llms_full_txt=build_llms_full_txt(inp),
        )

    else:
        crawl_result = await crawl_site(url)

        # If site already had llms.txt, return it directly — no need to rebuild
        if crawl_result.source == CrawlSource.EXISTING_LLMSTXT:
            return GenerateResponse(
                site_name=site_name or _site_name_from_url(crawl_result.site_url),
                site_url=crawl_result.site_url,
                source=CrawlSource.EXISTING_LLMSTXT,
                total_pages=crawl_result.total_pages,
                llms_txt=crawl_result.existing_llms_txt or "",
                llms_full_txt=crawl_result.existing_llms_full_txt or crawl_result.existing_llms_txt or "",
            )

        homepage_meta = await _fetch_homepage_meta(crawl_result.site_url)
        name = site_name or homepage_meta.get("site_name") or _site_name_from_url(crawl_result.site_url)
        desc = site_description or homepage_meta.get("description") or ""

        inp = BuildInput(
            site_name=name,
            site_description=desc,
            pages=crawl_result.pages,
            base_url=crawl_result.site_url,
        )

        return GenerateResponse(
            site_name=name,
            site_url=crawl_result.site_url,
            source=crawl_result.source,
            total_pages=crawl_result.total_pages,
            llms_txt=build_llms_txt(inp),
            llms_full_txt=build_llms_full_txt(inp),
        )


def _guess_site_url(owner: str, repo: str) -> str:
    """
    Make a best-guess at the docs site URL for a GitHub repo.
    e.g. facebook/docusaurus → https://docusaurus.io  (heuristic only)
    Falls back to github.com/owner/repo.
    """
    return f"https://github.com/{owner}/{repo}"


_KNOWN_CASINGS = {
    "fastapi": "FastAPI",
    "nextjs": "Next.js",
    "nuxtjs": "Nuxt.js",
    "vuejs": "Vue.js",
    "nodejs": "Node.js",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "graphql": "GraphQL",
    "openai": "OpenAI",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "github": "GitHub",
    "gitlab": "GitLab",
    "bitbucket": "Bitbucket",
    "vitepress": "VitePress",
    "docusaurus": "Docusaurus",
    "mkdocs": "MkDocs",
}


async def _fetch_homepage_meta(base_url: str) -> dict:
    """
    Fetch the homepage and extract og:site_name and og:description.
    Used to auto-populate site name and description when not provided.
    Returns {} on any failure — callers treat missing keys gracefully.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, max_redirects=3) as client:
            resp = await client.get(base_url, headers={"User-Agent": "llmstxt-generator/0.1"})
            if resp.status_code != 200:
                return {}
            soup = BeautifulSoup(resp.text, "html.parser")

            def _meta(prop: str, attr: str = "property") -> str:
                tag = soup.find("meta", {attr: prop})
                return (tag.get("content") or "").strip() if tag else ""

            site_name = (
                _meta("og:site_name")
                or _meta("application-name", attr="name")
            )
            description = (
                _meta("og:description")
                or _meta("description", attr="name")
            )
            return {"site_name": site_name or None, "description": description or None}
    except Exception as exc:
        logger.debug("Could not fetch homepage meta from %s: %s", base_url, exc)
        return {}


def _site_name_from_url(url: str) -> str:
    """Convert a site URL to a human-readable name."""
    host = urlparse(url).netloc.lower().removeprefix("www.").removeprefix("docs.")
    # Strip TLD for clean name: fastapi.tiangolo.com → FastAPI
    parts = host.split(".")
    name = parts[0] if parts else host
    name_lower = name.replace("-", "").replace("_", "")
    if name_lower in _KNOWN_CASINGS:
        return _KNOWN_CASINGS[name_lower]
    return name.replace("-", " ").title()
