import asyncio
import logging
from fastapi import HTTPException
from app.core.input_parser import parse_input
from app.core.ssg_detector import detect_ssg
from app.core.git.factory import get_git_client
from app.core.markdown_parser import parse_markdown
from app.models.schemas import IngestResponse, Page, InputType, SSGType

logger = logging.getLogger(__name__)

MARKDOWN_EXTENSIONS = {".md", ".mdx", ".markdown"}
MAX_CONCURRENT_FETCHES = 10   # stay well within rate limits
MAX_FILES = 500               # cap to prevent resource exhaustion


async def ingest_repo(url: str) -> IngestResponse:
    detected = parse_input(url)

    if detected.input_type != InputType.GIT_REPO:
        raise HTTPException(400, "URL is not a Git repository. Use /api/crawl for site URLs.")

    async with get_git_client(detected) as client:
        # 1. Fetch full file tree
        file_tree = await client.get_file_tree()

        # 2. Detect SSG from file tree
        ssg, docs_path = detect_ssg(file_tree)

        # 3. Filter markdown files inside the docs path
        md_files = _filter_markdown(file_tree, docs_path)

        if not md_files:
            raise HTTPException(404, f"No markdown files found under '{docs_path}' in this repo.")

        # 4. Cap file count to avoid resource exhaustion
        if len(md_files) > MAX_FILES:
            logger.warning(
                "Repo %s/%s has %d markdown files — capping at %d",
                detected.owner, detected.repo, len(md_files), MAX_FILES,
            )
            md_files = md_files[:MAX_FILES]

        # 5. Fetch + parse files concurrently (rate-limit-friendly batching)
        pages = await _fetch_pages(client, md_files)

    return IngestResponse(
        provider=detected.provider,
        owner=detected.owner,
        repo=detected.repo,
        ssg=ssg,
        docs_path=docs_path,
        total_pages=len(pages),
        pages=pages,
    )


def _filter_markdown(file_tree: list[str], docs_path: str) -> list[str]:
    """Return only markdown files that live under the docs_path."""
    # When docs_path is "." include all markdown, but cap applies downstream
    if docs_path == ".":
        prefix = ""
    else:
        prefix = docs_path.rstrip("/") + "/"

    return [
        f for f in file_tree
        if (not prefix or f.startswith(prefix))
        and any(f.lower().endswith(ext) for ext in MARKDOWN_EXTENSIONS)
        and not _is_excluded(f)
    ]


def _is_excluded(path: str) -> bool:
    """Skip node_modules, changelogs, test fixtures, etc."""
    lower = path.lower()
    excluded_dirs = {"node_modules", ".github", ".gitlab", "vendor", "__pycache__", ".venv"}
    excluded_files = {"changelog.md", "changes.md", "license.md", "contributing.md", "code_of_conduct.md"}
    parts = set(lower.split("/"))
    if parts & excluded_dirs:
        return True
    filename = lower.split("/")[-1]
    return filename in excluded_files


async def _fetch_pages(client, md_files: list[str]) -> list[Page]:
    """Fetch file contents in bounded concurrent batches, parse each into a Page."""
    sem = asyncio.Semaphore(MAX_CONCURRENT_FETCHES)
    pages = []

    async def fetch_one(path: str) -> Page | None:
        async with sem:
            try:
                content = await client.get_file_content(path)
                parsed = parse_markdown(content, path)
                return Page(
                    title=parsed["title"],
                    description=parsed["description"],
                    slug=parsed["slug"],
                    file_path=path,
                    body=parsed["body"],
                )
            except HTTPException:
                # Re-raise rate-limit and auth errors — don't swallow them
                raise
            except Exception as e:
                logger.warning("Skipping %s: %s", path, e)
                return None

    results = await asyncio.gather(*[fetch_one(f) for f in md_files], return_exceptions=True)

    for r in results:
        if isinstance(r, HTTPException):
            raise r
        if isinstance(r, Page):
            pages.append(r)

    return pages
