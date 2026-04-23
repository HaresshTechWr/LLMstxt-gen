import re
import ipaddress
from urllib.parse import urlparse
from app.models.schemas import InputType, GitProvider, DetectResponse

# Known Git hosting domains and their providers
GIT_PROVIDERS = {
    "github.com": GitProvider.GITHUB,
    "gitlab.com": GitProvider.GITLAB,
    "bitbucket.org": GitProvider.BITBUCKET,
    "codeberg.org": GitProvider.CODEBERG,
}

# API base URLs per provider
API_BASES = {
    GitProvider.GITHUB: "https://api.github.com",
    GitProvider.GITLAB: "https://gitlab.com/api/v4",
    GitProvider.BITBUCKET: "https://api.bitbucket.org/2.0",
    GitProvider.CODEBERG: "https://codeberg.org/api/v1",
}

# Gitea: path must be exactly /owner/repo (no file extension on repo segment)
GITEA_PATH_RE = re.compile(r"^/([^/]+)/([^/]+?)(?:\.git)?$")
FILE_EXTENSION_RE = re.compile(r"\.[a-zA-Z]{2,5}$")

# SSRF: block private/reserved hostnames and IPs
_BLOCKED_HOSTS = {"localhost", "0.0.0.0", "metadata.google.internal"}
_BLOCKED_HOST_RE = re.compile(
    r"(^127\.)|(^10\.)|(^172\.(1[6-9]|2[0-9]|3[01])\.)|(^192\.168\.)"
    r"|(^169\.254\.)|(^::1$)|(^fc00:)|(^fe80:)",
    re.IGNORECASE,
)

# Security: max URL length
MAX_URL_LENGTH = 2048


def parse_input(url: str) -> DetectResponse:
    """
    Determine if the input is a Git repo URL or a plain site URL.
    Validates against SSRF targets and enforces URL length limit.
    """
    url = url.strip().rstrip("/")

    if len(url) > MAX_URL_LENGTH:
        url = url[:MAX_URL_LENGTH]

    # Reject dangerous schemes before any further processing
    _lower = url.lower()
    if _lower.startswith("javascript:") or _lower.startswith("data:") or _lower.startswith("vbscript:"):
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="Unsupported URL scheme")

    # Normalise scheme — lowercase the whole URL before parsing
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    else:
        # Lowercase only the scheme+host portion to preserve case in path
        scheme_end = url.index("://") + 3
        url = url[:scheme_end].lower() + url[scheme_end:]

    parsed = urlparse(url)
    host = parsed.netloc.lower().removeprefix("www.").split(":")[0]  # strip port

    # Block SSRF targets for all paths
    if _is_ssrf_target(host):
        # Treat as a non-resolvable site URL — still return something useful
        # but flag it. For now return site_url so the crawler can reject it.
        return DetectResponse(
            input_type=InputType.SITE_URL,
            original_url=url,
            site_url=url,
        )

    # --- Known Git hosting domains ---
    if host in GIT_PROVIDERS:
        provider = GIT_PROVIDERS[host]
        owner, repo = _extract_owner_repo(parsed.path)
        if owner and repo:
            return DetectResponse(
                input_type=InputType.GIT_REPO,
                original_url=url,
                provider=provider,
                owner=owner,
                repo=repo,
                api_base=API_BASES[provider],
            )

    # --- Self-hosted Gitea / Forgejo heuristic ---
    # Only treat as Gitea if path is exactly /owner/repo (no file extension)
    match = GITEA_PATH_RE.match(parsed.path)
    if match:
        owner, repo = match.group(1), match.group(2)
        if not FILE_EXTENSION_RE.search(repo):
            # Build api_base from the parsed (trusted-scheme) host only
            gitea_api_base = f"https://{parsed.netloc}/api/v1"
            return DetectResponse(
                input_type=InputType.GIT_REPO,
                original_url=url,
                provider=GitProvider.GITEA,
                owner=owner,
                repo=repo,
                api_base=gitea_api_base,
            )

    # --- Plain site URL ---
    return DetectResponse(
        input_type=InputType.SITE_URL,
        original_url=url,
        site_url=url,
    )


def _is_ssrf_target(host: str) -> bool:
    """Return True if the host is a private/internal/reserved address."""
    if host in _BLOCKED_HOSTS:
        return True
    if _BLOCKED_HOST_RE.match(host):
        return True
    # Try parsing as IP address
    try:
        addr = ipaddress.ip_address(host)
        return not addr.is_global
    except ValueError:
        pass
    return False


_SAFE_SEGMENT_RE = re.compile(r"^[a-zA-Z0-9_.\-]+$")


def _extract_owner_repo(path: str) -> tuple[str | None, str | None]:
    """Extract owner and repo from a URL path like /owner/repo[/...]"""
    parts = [p for p in path.strip("/").split("/") if p]
    if len(parts) >= 2:
        owner = parts[0].removesuffix(".git")
        repo = parts[1].removesuffix(".git")
        # Only accept alphanumeric + safe chars — reject XSS / injection attempts
        if _SAFE_SEGMENT_RE.match(owner) and _SAFE_SEGMENT_RE.match(repo):
            return owner, repo
    return None, None
