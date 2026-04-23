# llms.txt generator

> **Make your docs readable by AI — no API key required.**

Generate [`llms.txt`](https://llmstxt.info) and `llms-full.txt` for any documentation site or Git repository using only HTTP and open-source tools. Paste a URL, get a file. Done.

---

## Mission

AI tools are most useful when they can actually understand a project. `llms.txt` is an emerging open standard that gives language models a structured map of a website — what it covers, what its pages are, and what they say — without requiring a full crawl. Most projects don't have one yet because generating it is tedious.

This project eliminates that friction entirely. Point it at a GitHub repo or a docs site and it produces a well-formed `llms.txt` (and a full-content `llms-full.txt`) in seconds, using zero AI and zero paid APIs.

**Motto: Structured for machines. Made by humans.**

---

## What is llms.txt?

`llms.txt` is to AI tools what `robots.txt` is to crawlers — a concise, structured map at a well-known path. It lists a site's pages with titles, URLs, and short descriptions so LLMs can understand a project's scope without scraping every page.

```
# FastAPI

> High performance, easy to learn, fast to code, ready for production.

## Tutorial

- [First Steps](https://fastapi.tiangolo.com/tutorial/first-steps/): Create your first FastAPI application.
- [Path Parameters](https://fastapi.tiangolo.com/tutorial/path-parameters/): Declare path parameters with type annotations.
```

`llms-full.txt` follows the same format but includes the complete body text of every page — useful for fine-tuning or context injection.

---

## Design

The project is split into a Python backend and a Next.js frontend. They are fully independent — the backend is a self-contained API and can be used without the UI.

### Architecture

```
llmstxt-generator/
├── backend/                   # FastAPI API server
│   ├── main.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── app/
│       ├── api/routes.py      # Endpoint definitions
│       ├── models/schemas.py  # Pydantic request/response models
│       └── core/
│           ├── input_parser.py      # URL detection + SSRF protection
│           ├── ssg_detector.py      # SSG framework detection
│           ├── markdown_parser.py   # Frontmatter + body extraction
│           ├── ingest_service.py    # Git repo ingestion orchestrator
│           ├── crawl_service.py     # Site crawl orchestrator
│           ├── generate_service.py  # End-to-end generate orchestrator
│           ├── builder/
│           │   └── llmstxt_builder.py   # llms.txt / llms-full.txt formatter
│           ├── git/
│           │   ├── github.py        # GitHub REST API client
│           │   ├── gitlab.py        # GitLab REST API client
│           │   ├── bitbucket.py     # Bitbucket REST API client
│           │   └── gitea.py         # Gitea/Forgejo/Codeberg API client
│           └── crawler/
│               ├── http_client.py       # Shared httpx client + URL validator
│               ├── llmstxt_detector.py  # Checks for existing llms.txt
│               ├── sitemap_parser.py    # sitemap.xml parser
│               ├── homepage_crawler.py  # Nav-link homepage crawler
│               ├── playwright_crawler.py # JS-rendered site fallback
│               └── page_extractor.py   # HTML → title / description / body
├── frontend/                  # Next.js 16 web UI
│   ├── Dockerfile
│   └── app/
│       ├── lib/
│       │   ├── api.ts         # Typed fetch wrapper
│       │   └── types.ts       # Shared TypeScript types
│       ├── components/
│       │   ├── ProgressSteps.tsx  # Animated step indicator
│       │   └── ResultsPanel.tsx   # Tabbed output with copy/download
│       └── page.tsx           # Main single-page UI
├── docker-compose.yml
└── .env.example
```

### How generation works

```
POST /api/generate
         │
         ▼
   parse_input(url)
         │
         ├─── Git repo? ──────────────────────────────────────────────────┐
         │                                                                 │
         │    get_file_tree()                                              │
         │         │                                                       │
         │    detect_ssg()  →  docs_path                                  │
         │         │                                                       │
         │    fetch markdown files (async, max 10 concurrent)             │
         │         │                                                       │
         │    parse frontmatter + body                                     │
         │                                                                 │
         └─── Site URL? ───────────────────────────────────────────────┐  │
                                                                        │  │
              1. Check /llms.txt  →  return as-is if found             │  │
              2. Parse /sitemap.xml  →  fetch each URL                 │  │
              3. Crawl homepage nav links (BFS, up to 200 pages)       │  │
              4. Playwright fallback if JS-rendered and enabled  ───────┘  │
                                                                           │
                                              ◄────────────────────────────┘
                                        pages[]
                                              │
                                    build_llms_txt()
                                    build_llms_full_txt()
                                              │
                                         response
```

### Design principles

- **No AI, no paid APIs.** Every step is deterministic: HTTP, regex, HTML parsing, frontmatter extraction.
- **SSRF protection.** All URLs are validated before any network request. Private IP ranges, loopback addresses, and dangerous schemes are blocked.
- **Polite crawling.** Concurrent requests are capped (10 for Git API, 5 for site crawling). A descriptive `User-Agent` header is sent on every request.
- **Deduplication.** If the same meta description appears on more than 50% of crawled pages, it is identified as a site-level description and stripped from individual pages.
- **Progressive fallback.** For site URLs the crawler tries three strategies in order — existing `llms.txt`, sitemap, homepage links — and only uses the more expensive strategy if the cheaper one fails.
- **Opt-in Playwright.** JavaScript-rendered sites are supported via a Playwright fallback, but it must be explicitly enabled. The core binary stays lean by default.

---

## Features

| Feature | Detail |
|---------|--------|
| Git repo input | GitHub, GitLab, Bitbucket, Codeberg, self-hosted Gitea/Forgejo |
| Site URL input | Checks existing `llms.txt` → sitemap → homepage crawl |
| SSG detection | Docusaurus, MkDocs, VitePress, Starlight, Hugo, Jekyll, Gatsby, Next.js |
| Auto metadata | Site name and description extracted from Open Graph tags |
| Description dedup | Site-wide repeated descriptions are stripped per-page |
| SSRF protection | Blocks all private/loopback/link-local IP ranges |
| JS-site fallback | Playwright + Chromium, opt-in via `ENABLE_PLAYWRIGHT=true` |
| Output | Both `llms.txt` (compact) and `llms-full.txt` (with full page bodies) |
| No AI required | Pure HTTP + open source parsing tools |

---

## Usage

### Web UI

Open `http://localhost:3000` after starting the server.

**Generate from any URL**

1. Paste a Git repository URL or a documentation site URL into the input box.
2. Click **Generate** (or press Enter).
3. Watch the three progress steps — Detecting → Fetching → Building.
4. When done, two output tabs appear: `llms.txt` and `llms-full.txt`.
5. Use **Copy** to copy the content to your clipboard, or **Download** to save the file directly.

**Optional overrides**

Click *Set site name / description* to expand two optional fields:

- **Site name** — overrides the auto-detected name (from `og:site_name` or the domain). Useful when the detected name is wrong or abbreviated.
- **Site description** — overrides the auto-detected description (from `og:description`). Max 1 000 characters.

Leave both blank and they are detected automatically.

**Example URLs to try**

The UI ships with four quick-fill buttons:

| Button | What it demonstrates |
|--------|---------------------|
| `github.com/tiangolo/fastapi` | MkDocs repo — Git ingestion path |
| `github.com/withastro/starlight` | Starlight/Astro repo — SSG detection |
| `docs.python.org` | Large sitemap-based site |
| `vitepress.dev` | VitePress site — SSG homepage crawl |

---

### API (curl / HTTP)

The backend can be used directly without the UI.

**Generate `llms.txt` for a Git repository**

```bash
curl -s -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/tiangolo/fastapi"}' \
  | jq -r '.llms_txt'
```

**Generate `llms.txt` for a documentation site**

```bash
curl -s -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://docs.python.org"}' \
  | jq -r '.llms_txt'
```

**Override the site name and description**

```bash
curl -s -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://vitepress.dev",
    "site_name": "VitePress",
    "site_description": "Vite & Vue powered static site generator."
  }' | jq '{site_name, total_pages, source}'
```

**Save both output files to disk**

```bash
RESPONSE=$(curl -s -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/withastro/starlight"}')

echo "$RESPONSE" | jq -r '.llms_txt'      > llms.txt
echo "$RESPONSE" | jq -r '.llms_full_txt' > llms-full.txt
```

**Check what type of input a URL is (no content fetched)**

```bash
curl -s -X POST http://localhost:8000/api/detect \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/tiangolo/fastapi"}' | jq .
# → { "input_type": "git_repo", "provider": "github", "owner": "tiangolo", "repo": "fastapi", ... }
```

**Inspect only the crawled pages from a site (without generating output)**

```bash
curl -s -X POST http://localhost:8000/api/crawl \
  -H "Content-Type: application/json" \
  -d '{"url": "https://docs.python.org"}' \
  | jq '{source, total_pages, first_page: .pages[0]}'
```

---

### Common patterns

**Add `llms.txt` to your own project**

```bash
# From a GitHub repo
curl -s -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/your-org/your-repo"}' \
  | jq -r '.llms_txt' > llms.txt

# Commit it alongside your docs
git add llms.txt && git commit -m "add llms.txt"
```

**Use `llms-full.txt` as context for an LLM**

```bash
curl -s -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com/your-org/your-repo"}' \
  | jq -r '.llms_full_txt' > context.txt

# Then pass context.txt into your LLM workflow
```

**Handle a JavaScript-heavy site**

If you get `"No pages found. The site may require JavaScript rendering."`, restart with Playwright enabled:

```bash
# Docker
INSTALL_PLAYWRIGHT=true ENABLE_PLAYWRIGHT=true docker compose up --build

# Local
pip install playwright && playwright install chromium
ENABLE_PLAYWRIGHT=true uvicorn main:app --reload
```

---

## How to run

**You need two things installed before starting:**

- **Python 3.11+** — [python.org/downloads](https://www.python.org/downloads)
- **Node.js 20+** — [nodejs.org](https://nodejs.org)

Check you have them by running `python3 --version` and `node --version` in a terminal. Then follow the steps for your operating system below.

---

### macOS / Linux

**Step 1 — Clone the project**

```bash
git clone https://github.com/your-org/llmstxt-generator.git
cd llmstxt-generator
```

**Step 2 — Run the start script**

```bash
./start.sh
```

That's it. The script will:

- Check your Python and Node.js versions
- Install all dependencies on first run (takes ~1 min, skipped on later runs)
- Start the backend and frontend
- Open `http://localhost:3000` in your browser automatically

Press `Ctrl+C` to stop both servers.

---

### Windows

**Step 1 — Clone the project**

```powershell
git clone https://github.com/your-org/llmstxt-generator.git
cd llmstxt-generator
```

**Step 2 — Allow the script to run** (one-time, required by Windows)

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

**Step 3 — Run the start script**

```powershell
.\start.ps1
```

The script does the same as above — installs everything, starts both servers, and opens the browser. Press `Ctrl+C` to stop.

---

### What the script output looks like

```
  llms.txt generator
  ────────────────────────────────

  ✓ Python 3.12
  ✓ Node.js 22.0.0

  Installing backend dependencies (first run only)...
  Installing frontend dependencies (first run only, may take a minute)...

  ✓ Backend ready
  ✓ Frontend ready

  Starting servers...

  ✓ Backend  →  http://localhost:8000
  ✓ Frontend →  http://localhost:3000

  Ready. Press Ctrl+C to stop.
```

---

### Setting a GitHub token (recommended)

Without a token, GitHub's API allows 60 requests per hour. Large repositories will hit this limit. A personal access token raises it to 5 000 requests per hour.

**The token is used server-side only.** It is read by the backend from an environment variable, used exclusively in the `Authorization` header of outbound GitHub API requests, and is never logged, never returned in any API response, and never sent to the browser. The `.gitignore` in this project excludes `.env` from version control, so it cannot be accidentally committed.

**1. Get a token**

Go to [github.com/settings/tokens](https://github.com/settings/tokens) → *Generate new token (classic)* → grant no scopes (public repos require none) → copy the token.

**2. Add it to `.env` in the project root**

```
llmstxt-generator/
└── .env        ← edit this file
```

Copy the example file if `.env` doesn't exist yet:

```bash
cp .env.example .env
```

Open `.env` and set the token on the `GITHUB_TOKEN` line:

```
GITHUB_TOKEN=ghp_your_token_here
```

Save the file. That's all — do not commit it, do not share it.

- **`./start.sh` / `.\start.ps1`** — loads `.env` automatically before starting the backend
- **Docker** — `docker-compose.yml` reads `.env` automatically

The token goes no further than the backend process. The frontend never sees it.

---

### If something goes wrong

| Problem | Fix |
|---------|-----|
| `Python not found` | Install Python 3.11+ from [python.org](https://python.org/downloads) |
| `Node.js not found` | Install Node.js 20+ from [nodejs.org](https://nodejs.org) |
| `Port 8000 / 3000 in use` | Stop whatever is running on that port, then re-run the script |
| Backend starts but UI is blank | Check `/tmp/llmstxt-backend.log` (macOS/Linux) or `%TEMP%\llmstxt-backend.log` (Windows) |
| GitHub rate limit error | Add `GITHUB_TOKEN=ghp_your_token` to `.env` in the project root — see "Setting a GitHub token" above |

---

### Docker alternative

If you have [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed, you can use that instead:

```bash
cp .env.example .env
docker compose up --build
```

Open `http://localhost:3000` when the build finishes. Use `Ctrl+C` to stop.

---

## Environment variables

All variables are optional unless noted.

| Variable | Default | Description |
|----------|---------|-------------|
| `ENV` | `""` | Set to `production` to disable Swagger UI |
| `ALLOWED_ORIGINS` | `*` (dev) / `""` (prod) | Comma-separated CORS origins for the backend |
| `GITHUB_TOKEN` | — | GitHub personal access token — raises rate limit from 60 to 5 000 req/hr |
| `PORT` | `8000` | Backend listen port |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend URL baked into the Next.js build |
| `FRONTEND_PORT` | `3000` | Frontend host port (Docker only) |
| `BACKEND_PORT` | `8000` | Backend host port (Docker only) |
| `ENABLE_PLAYWRIGHT` | `false` | Enable Playwright JS fallback at runtime |
| `INSTALL_PLAYWRIGHT` | `false` | Bake Playwright + Chromium into the Docker image at build time |

---

## API reference

Base URL: `http://localhost:8000/api`

All endpoints accept and return JSON.

### `POST /api/generate`

The main endpoint. Accepts any URL and runs the full pipeline.

```json
// Request
{
  "url": "https://fastapi.tiangolo.com",
  "site_name": "FastAPI",          // optional — auto-detected if omitted
  "site_description": "..."        // optional — auto-detected if omitted
}

// Response
{
  "site_name": "FastAPI",
  "site_url": "https://fastapi.tiangolo.com",
  "source": "sitemap",
  "total_pages": 153,
  "llms_txt": "# FastAPI\n\n> ...",
  "llms_full_txt": "# FastAPI\n\n> ...\n\n<full content>"
}
```

`source` values: `git_repo` · `sitemap` · `homepage_crawl` · `existing_llmstxt`

### `POST /api/detect`

Detects whether a URL is a Git repo or a site URL, and identifies the provider.

### `POST /api/ingest`

Fetches and parses all markdown documentation from a Git repository.

### `POST /api/crawl`

Crawls a documentation site URL and returns extracted pages.

### `GET /health`

Returns `{"status": "ok", "version": "0.1.0"}`. Used as the Docker healthcheck.

---

## Supported inputs

### Git repositories

| Provider | Example |
|----------|---------|
| GitHub | `https://github.com/tiangolo/fastapi` |
| GitLab | `https://gitlab.com/owner/repo` |
| Bitbucket | `https://bitbucket.org/owner/repo` |
| Codeberg | `https://codeberg.org/owner/repo` |
| Gitea (self-hosted) | `https://your-gitea.example.com/owner/repo` |

### Detected SSG frameworks

Docusaurus · MkDocs · VitePress · Starlight · Hugo · Jekyll · Gatsby · Next.js

### Documentation sites

Any public URL. The crawler tries these strategies in order:

1. `/llms.txt` — returns the existing file directly
2. `/sitemap.xml` (including sitemap indexes) — up to 500 URLs
3. Homepage nav links — BFS up to 200 pages
4. Playwright headless browser — opt-in fallback for JS-rendered sites

---

## Running tests

All test files are standalone scripts — no test framework required.

```bash
cd backend
source .venv/bin/activate

python3 test_phase1.py   # Input parser + SSG detector        (40 tests)
python3 test_phase2.py   # Markdown parser + Git ingest       (13 tests)
python3 test_phase3.py   # Crawler pipeline                   (33 tests)
python3 test_phase4.py   # llms.txt builder                   (35 tests)
```

All tests pass without network access (unit tests only).

---

## Limitations

| Limitation | Notes |
|------------|-------|
| JavaScript-rendered sites | Require `ENABLE_PLAYWRIGHT=true` or return 0 pages |
| Private repositories | No auth token handling yet |
| GitHub rate limit | 60 req/hr unauthenticated; set `GITHUB_TOKEN` for 5 000/hr |
| Max pages | 500 from Git repos, 200 from site crawls |

---

## Tech stack

| Layer | Technology |
|-------|-----------|
| API framework | FastAPI + Uvicorn |
| HTTP client | httpx (async) |
| Data validation | Pydantic v2 |
| HTML parsing | BeautifulSoup4 |
| Content extraction | trafilatura |
| Markdown parsing | python-frontmatter + mistune |
| Sitemap parsing | custom BS4 parser |
| JS rendering | Playwright (optional) |
| Frontend | Next.js 16 + React 19 + Tailwind CSS 4 |
| Containerisation | Docker + Compose |
