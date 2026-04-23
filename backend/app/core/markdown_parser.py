import re
import frontmatter


def parse_markdown(content: str, file_path: str) -> dict:
    """
    Extract title, description, and body from a markdown file.

    Priority for title:
      1. Frontmatter `title`
      2. First # heading in content
      3. Filename stem

    Priority for description:
      1. Frontmatter `description`
      2. Frontmatter `summary` / `excerpt`
      3. First non-empty paragraph after the title heading
    """
    try:
        post = frontmatter.loads(content)
        meta = post.metadata
        body = post.content
    except Exception:
        meta = {}
        body = content

    title = (
        meta.get("title")
        or meta.get("name")
        or _first_heading(body)
        or _stem(file_path)
    )

    description = (
        meta.get("description")
        or meta.get("summary")
        or meta.get("excerpt")
        or _first_paragraph(body)
    )

    return {
        "title": _clean(title),
        "description": _clean(description),
        "body": body,
        "slug": _path_to_slug(file_path),
    }


# ── Helpers ──────────────────────────────────────────────────────────────────

def _first_heading(text: str) -> str | None:
    """Extract text from the first # Heading line."""
    match = re.search(r"^#{1,3}\s+(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else None


def _first_paragraph(text: str) -> str | None:
    """
    Return the first meaningful paragraph (non-heading, non-empty, non-code).
    Strips inline markdown and truncates to 160 chars.
    """
    # Remove fenced code blocks entirely
    text = re.sub(r"```[\s\S]*?```", "", text)
    # Strip backticks but keep the inline code content
    text = re.sub(r"`([^`]+)`", r"\1", text)

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            continue
        if line.startswith(("---", "===", "```", "<!--", "import ", ":::")):
            continue
        # Strip inline markdown (bold, italic, links)
        line = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", line)
        line = re.sub(r"\*{1,2}([^*]+)\*{1,2}", r"\1", line)
        line = re.sub(r"_{1,2}([^_]+)_{1,2}", r"\1", line)
        if len(line) > 10:
            return line[:160].rstrip() + ("…" if len(line) > 160 else "")
    return None


def _stem(path: str) -> str:
    """Filename without extension, underscores/dashes replaced with spaces, title-cased."""
    name = path.split("/")[-1]
    name = re.sub(r"\.(md|mdx|markdown)$", "", name, flags=re.IGNORECASE)
    return name.replace("-", " ").replace("_", " ").title()


def _path_to_slug(path: str) -> str:
    """Convert file path to a URL-friendly slug."""
    slug = re.sub(r"\.(md|mdx|markdown)$", "", path, flags=re.IGNORECASE)
    slug = re.sub(r"/(index|readme)$", "", slug, flags=re.IGNORECASE)
    return slug.strip("/")


def _clean(value) -> str:
    """Ensure value is a non-None stripped string."""
    if not value:
        return ""
    return str(value).strip()
