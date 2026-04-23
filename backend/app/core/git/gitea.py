from urllib.parse import quote
from fastapi import HTTPException
from app.core.git.base import GitClient


class GiteaClient(GitClient):
    """
    Gitea / Forgejo / Codeberg REST API client.
    The Gitea API mirrors GitHub's tree endpoint.
    File tree: GET /repos/{owner}/{repo}/git/trees/HEAD?recursive=1
    File content: GET /repos/{owner}/{repo}/raw/{branch}/{path}
    """

    async def get_file_tree(self) -> list[str]:
        url = f"{self.api_base}/repos/{self.owner}/{self.repo}/git/trees/HEAD"
        # Do NOT send empty token param — some instances interpret it as failed auth
        resp = await self._client.get(url, params={"recursive": "1"})
        self._raise_for_status(resp, "Gitea file tree")
        data = resp.json()
        return [
            item["path"]
            for item in data.get("tree", [])
            if item.get("type") == "blob"
        ]

    async def get_file_content(self, path: str) -> str:
        encoded_path = quote(path, safe="/")
        url = f"{self.api_base}/repos/{self.owner}/{self.repo}/raw/{encoded_path}"
        resp = await self._client.get(url)
        self._raise_for_status(resp, f"Gitea file: {path}")
        return resp.text

    def _raise_for_status(self, resp, context: str):
        if resp.status_code == 404:
            raise HTTPException(404, f"Not found — {context}")
        if resp.status_code == 429:
            raise HTTPException(429, "Rate limit reached. Try again later.")
        resp.raise_for_status()
