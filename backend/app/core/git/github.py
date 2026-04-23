import logging
import os
from urllib.parse import quote
from fastapi import HTTPException
from app.core.git.base import GitClient

logger = logging.getLogger(__name__)


class GitHubClient(GitClient):
    """
    GitHub REST API v3 client.
    File tree: GET /repos/{owner}/{repo}/git/trees/HEAD?recursive=1
    File content: GET /repos/{owner}/{repo}/contents/{path}  (raw Accept header)
    Rate limit: 60 req/hr unauthenticated, 5000 with token.
    """

    def _default_headers(self) -> dict:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
            logger.debug("GitHub client: using authenticated requests")
        else:
            logger.debug("GitHub client: using unauthenticated requests (60 req/hr limit)")
        return headers

    async def get_file_tree(self) -> list[str]:
        url = f"{self.api_base}/repos/{self.owner}/{self.repo}/git/trees/HEAD"
        resp = await self._client.get(url, params={"recursive": "1"})
        self._raise_for_status(resp, "GitHub file tree")

        data = resp.json()
        if data.get("truncated"):
            import logging
            logging.getLogger(__name__).warning(
                "GitHub tree truncated for %s/%s — repo may have >100k files",
                self.owner, self.repo,
            )

        return [
            item["path"]
            for item in data.get("tree", [])
            if item["type"] == "blob"
        ]

    async def get_file_content(self, path: str) -> str:
        encoded_path = quote(path, safe="/")
        url = f"{self.api_base}/repos/{self.owner}/{self.repo}/contents/{encoded_path}"
        resp = await self._client.get(url, headers={
            "Accept": "application/vnd.github.raw+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        self._raise_for_status(resp, f"GitHub file: {path}")
        return resp.text

    def _raise_for_status(self, resp, context: str):
        if resp.status_code == 404:
            raise HTTPException(404, f"Not found — {context}")
        if resp.status_code == 403:
            raise HTTPException(429, "GitHub rate limit reached. Try again later.")
        if resp.status_code == 451:
            raise HTTPException(451, "Repository unavailable for legal reasons.")
        resp.raise_for_status()
