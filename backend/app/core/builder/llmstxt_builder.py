"""
Builds llms.txt and llms-full.txt from structured page data.

llms.txt format (per spec at llmstxt.org):
─────────────────────────────────────────
# Site Name

> Optional site description

## Section Name

- [Page Title](url): Short description
- [Page Title](url): Short description

## Another Section

- [Page Title](url): Short description
─────────────────────────────────────────

llms-full.txt: same header/section structure as llms.txt.
Each H2 section contains the complete file list first (keeping it
contiguous and parseable), then the full body content for each page
follows as prose blocks within the same section.
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Protocol


class PageLike(Protocol):
    title: str
    description: str
    slug: str
    body: str


@dataclass
class BuildInput:
    site_name: str
    site_description: str
    pages: list          # list of PageLike objects
    base_url: str = ""   # used to build absolute URLs for crawl pages


def build_llms_txt(inp: BuildInput) -> str:
    """Generate llms.txt content."""
    sections = _group_into_sections(inp.pages)
    lines: list[str] = []

    # Header
    lines.append(f"# {inp.site_name}")
    lines.append("")
    if inp.site_description:
        lines.append(f"> {inp.site_description}")
        lines.append("")

    for section_name, pages in sections.items():
        lines.append(f"## {section_name}")
        lines.append("")
        for page in pages:
            url = _page_url(page, inp.base_url)
            desc = _format_description(page.description)
            if desc:
                lines.append(f"- [{page.title}]({url}): {desc}")
            else:
                lines.append(f"- [{page.title}]({url})")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def build_llms_full_txt(inp: BuildInput) -> str:
    """
    Generate llms-full.txt content.
    Same structure as llms.txt but each entry is followed by its full body.
    """
    sections = _group_into_sections(inp.pages)
    lines: list[str] = []

    # Header
    lines.append(f"# {inp.site_name}")
    lines.append("")
    if inp.site_description:
        lines.append(f"> {inp.site_description}")
        lines.append("")

    for section_name, pages in sections.items():
        lines.append(f"## {section_name}")
        lines.append("")

        # File list first — kept contiguous so parsers can read it cleanly.
        for page in pages:
            url = _page_url(page, inp.base_url)
            desc = _format_description(page.description)
            if desc:
                lines.append(f"- [{page.title}]({url}): {desc}")
            else:
                lines.append(f"- [{page.title}]({url})")

        # Full body content follows the complete list for this section.
        for page in pages:
            body = (page.body or "").strip()
            if body:
                lines.append("")
                lines.append(f"**{page.title}**")
                lines.append("")
                lines.append(body)

        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _group_into_sections(pages: list) -> dict[str, list]:
    """
    Group pages into sections based on their slug/path structure.

    Examples:
      docs/guide/intro     → "Guide"
      docs/api/reference   → "Api"
      docs/index           → "Docs"
      /                    → "Overview"
    """
    sections: dict[str, list] = {}

    for page in pages:
        section = _infer_section(page.slug)
        sections.setdefault(section, []).append(page)

    # Sort sections: put "Overview"/"Introduction"/"Guide" first
    priority = {"Overview": 0, "Introduction": 1, "Guide": 2, "Getting Started": 3}
    return dict(sorted(sections.items(), key=lambda x: (priority.get(x[0], 99), x[0])))


_GENERIC_SEGMENTS  = {"docs", "documentation", "content", "pages", "src"}
_GENERIC_FILENAMES = {"index", "readme", "overview"}


def _infer_section(slug: str) -> str:
    """Derive a human-readable section name from a URL slug."""
    slug = slug.strip("/")
    if not slug or slug == "/":
        return "Overview"

    parts = [p for p in slug.split("/") if p]

    # Strip all leading generic path segments (e.g. src/content/docs/…)
    stripped: list[str] = list(parts)
    while len(stripped) > 1 and stripped[0].lower() in _GENERIC_SEGMENTS:
        stripped = stripped[1:]

    # The first remaining part is the section candidate
    candidate = stripped[0]

    # If the candidate is a generic filename (index, readme) with nothing after,
    # fall back to the last meaningful parent we stripped
    if candidate.lower() in _GENERIC_FILENAMES:
        meaningful = [p for p in parts[:-1] if p.lower() not in _GENERIC_SEGMENTS]
        if meaningful:
            candidate = meaningful[-1]
        else:
            # Everything was generic — use the last stripped generic as section
            generic_parents = [p for p in parts[:-1] if p.lower() in _GENERIC_SEGMENTS]
            candidate = generic_parents[-1] if generic_parents else parts[-1]

    section = candidate.replace("-", " ").replace("_", " ").strip()
    if not section:
        return "Overview"
    result = section.title()
    # Bare version numbers (e.g. "3", "3.10", "v2") make poor section headings
    if re.match(r"^[Vv]?\d+(\.\d+)*$", result):
        result = f"Version {result.lstrip('Vv')}"
    return result


def _page_url(page, base_url: str) -> str:
    """
    Return the best URL for a page entry.
    CrawlPage has .url; Page (git) has .slug — we build from base_url + slug.
    """
    if hasattr(page, "url") and page.url and page.url.startswith("http"):
        return page.url
    slug = getattr(page, "slug", "") or ""
    if base_url:
        return base_url.rstrip("/") + "/" + slug.lstrip("/")
    return slug


def _format_description(desc: str) -> str:
    """Truncate description to 120 chars, strip newlines."""
    if not desc:
        return ""
    desc = re.sub(r"\s+", " ", desc).strip()
    if len(desc) > 120:
        desc = desc[:117].rstrip() + "..."
    return desc
