from fastapi import APIRouter, HTTPException
from app.models.schemas import (
    DetectRequest, DetectResponse,
    IngestRequest, IngestResponse,
    CrawlRequest, CrawlResponse,
    GenerateRequest, GenerateResponse,
    InputType,
)
from app.core.input_parser import parse_input
from app.core.ingest_service import ingest_repo
from app.core.crawl_service import crawl_site
from app.core.generate_service import generate

router = APIRouter()


@router.post("/detect", response_model=DetectResponse)
async def detect(request: DetectRequest) -> DetectResponse:
    """
    Detects input type, Git provider, and normalises the URL.
    SSG detection is done in /ingest (requires fetching file tree).
    """
    if not request.url or not request.url.strip():
        raise HTTPException(status_code=422, detail="url must not be empty")

    result = parse_input(request.url)
    return result


@router.post("/ingest", response_model=IngestResponse)
async def ingest(request: IngestRequest) -> IngestResponse:
    """
    Phase 2 endpoint — fetches the repo file tree, detects the SSG,
    and returns all parsed markdown pages with title, description, slug, and body.
    """
    if not request.url or not request.url.strip():
        raise HTTPException(status_code=422, detail="url must not be empty")

    return await ingest_repo(request.url)


@router.post("/crawl", response_model=CrawlResponse)
async def crawl(request: CrawlRequest) -> CrawlResponse:
    """
    Phase 3 endpoint — crawls a site URL.
    Flow: check existing llms.txt → sitemap.xml → homepage crawl fallback.
    """
    if not request.url or not request.url.strip():
        raise HTTPException(status_code=422, detail="url must not be empty")

    return await crawl_site(request.url)


@router.post("/generate", response_model=GenerateResponse)
async def generate_llmstxt(request: GenerateRequest) -> GenerateResponse:
    """
    Phase 4 — main endpoint.
    Accepts any URL (Git repo or site), runs ingest or crawl automatically,
    and returns both llms.txt and llms-full.txt as strings.
    """
    if not request.url or not request.url.strip():
        raise HTTPException(status_code=422, detail="url must not be empty")

    return await generate(
        url=request.url,
        site_name=request.site_name,
        site_description=request.site_description,
    )
