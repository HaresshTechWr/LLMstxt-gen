from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class InputType(str, Enum):
    GIT_REPO = "git_repo"
    SITE_URL = "site_url"


class GitProvider(str, Enum):
    GITHUB = "github"
    GITLAB = "gitlab"
    BITBUCKET = "bitbucket"
    CODEBERG = "codeberg"
    GITEA = "gitea"
    UNKNOWN = "unknown"


class SSGType(str, Enum):
    DOCUSAURUS = "docusaurus"
    MKDOCS = "mkdocs"
    HUGO = "hugo"
    JEKYLL = "jekyll"
    ASTRO = "astro"
    STARLIGHT = "starlight"
    VITEPRESS = "vitepress"
    GATSBY = "gatsby"
    NEXTJS = "nextjs"
    UNKNOWN = "unknown"


class DetectRequest(BaseModel):
    url: str


class DetectResponse(BaseModel):
    input_type: InputType
    original_url: str

    # Git repo fields
    provider: Optional[GitProvider] = None
    owner: Optional[str] = None
    repo: Optional[str] = None
    api_base: Optional[str] = None

    # SSG detection (populated after API call in Phase 2, stubbed in Phase 1)
    ssg: Optional[SSGType] = None
    docs_path: Optional[str] = None

    # Site URL fields
    site_url: Optional[str] = None


class IngestRequest(BaseModel):
    url: str


class Page(BaseModel):
    title: str
    description: str
    slug: str
    file_path: str
    body: str


class IngestResponse(BaseModel):
    provider: Optional[GitProvider] = None
    owner: Optional[str] = None
    repo: Optional[str] = None
    ssg: SSGType
    docs_path: str
    total_pages: int
    pages: list[Page]


class CrawlSource(str, Enum):
    EXISTING_LLMSTXT = "existing_llmstxt"
    SITEMAP = "sitemap"
    HOMEPAGE_CRAWL = "homepage_crawl"


class CrawlRequest(BaseModel):
    url: str


class CrawlPage(BaseModel):
    title: str
    description: str
    slug: str
    url: str
    body: str


class CrawlResponse(BaseModel):
    site_url: str
    source: CrawlSource
    total_pages: int
    pages: list[CrawlPage]
    # If existing llms.txt was found, include the raw content
    existing_llms_txt: Optional[str] = None
    existing_llms_full_txt: Optional[str] = None


class GenerateRequest(BaseModel):
    url: str
    site_name: Optional[str] = Field(default=None, max_length=200)
    site_description: Optional[str] = Field(default=None, max_length=1000)


class GenerateResponse(BaseModel):
    site_name: str
    site_url: str
    source: str                  # "git_repo" | CrawlSource value
    total_pages: int
    llms_txt: str
    llms_full_txt: str
