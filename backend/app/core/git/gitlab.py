from urllib.parse import quote
from fastapi import HTTPException
from app.core.git.base import GitClient


class GitLabClient(GitClient):
    """
    GitLab REST API v4 client.
    File tree: GET /projects/{id}/repository/tree?recursive=true
    File content: GET /projects/{id}/repository/files/{path}/raw
    """

    @property
    def _project_id(self) -> str:
        return quote(f"{self.owner}/{self.repo}", safe="")

    async def get_file_tree(self) -> list[str]:
        paths = []
        page = 1
        while True:
            url = f"{self.api_base}/projects/{self._project_id}/repository/tree"
            resp = await self._client.get(url, params={
                "recursive": "true",
                "per_page": 100,
                "page": page,
            })
            self._raise_for_status(resp, "GitLab file tree")
            items = resp.json()
            if not items:
                break
            paths.extend(item["path"] for item in items if item["type"] == "blob")
            # httpx normalises headers to lowercase — use lowercase key
            next_page = resp.headers.get("x-next-page", "")
            if not next_page:
                break
            page += 1
        return paths

    async def get_file_content(self, path: str) -> str:
        encoded_path = quote(path, safe="")
        url = f"{self.api_base}/projects/{self._project_id}/repository/files/{encoded_path}/raw"
        resp = await self._client.get(url, params={"ref": "HEAD"})
        self._raise_for_status(resp, f"GitLab file: {path}")
        return resp.text

    def _raise_for_status(self, resp, context: str):
        if resp.status_code == 404:
            raise HTTPException(404, f"Not found — {context}")
        if resp.status_code == 429:
            raise HTTPException(429, "GitLab rate limit reached. Try again later.")
        resp.raise_for_status()
