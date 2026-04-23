import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router

VERSION = "0.1.0"

_is_prod = os.getenv("ENV", "").lower() == "production"

# Comma-separated list of allowed origins; defaults to "*" in development.
_raw_origins = os.getenv("ALLOWED_ORIGINS", "" if _is_prod else "*")
_allowed_origins: list[str] = (
    ["*"] if _raw_origins.strip() == "*"
    else [o.strip() for o in _raw_origins.split(",") if o.strip()]
)

app = FastAPI(
    title="llmstxt-generator",
    description="Generate llms.txt and llms-full.txt for any docs site or Git repo",
    version=VERSION,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)

app.include_router(router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "version": VERSION}
