from urllib.parse import quote
from fastapi import HTTPException
from app.core.git.base import GitClient


class BitbucketClient(GitClient):
    """
    Bitbucket Cloud REST API 2.0 client.
    File tree: GET /repositories/{owner}/{repo}/src/{commit}/ (recursive directory walk)
    File content: GET /repositories/{owner}/{repo}/src/HEAD/{path}
    """

    async def get_file_tree(self) -> list[str]:
        """
        Recursively walk the repo by traversing directory listings.
        Bitbucket /src returns both files and directories; we recurse into dirs.
        """
        # Get the default branch / latest commit hash first
        commit = await self._get_head_commit()
        paths: list[str] = []
        await self._walk_directory(commit, "", paths)
        return paths

    async def _get_head_commit(self) -> str:
        """Resolve HEAD to a concrete commit hash."""
        url = f"{self.api_base}/repositories/{self.owner}/{self.repo}/commits"
        resp = await self._client.get(url, params={"pagelen": 1})
        self._raise_for_status(resp, "Bitbucket commits")
        data = resp.json()
        values = data.get("values", [])
        if not values:
            raise HTTPException(404, "Repository has no commits.")
        return values[0]["hash"]

    async def _walk_directory(self, commit: str, dir_path: str, paths: list[str]):
        """Recursively walk a directory and collect all file paths."""
        url = f"{self.api_base}/repositories/{self.owner}/{self.repo}/src/{commit}/{dir_path}"
        page_url: str | None = url
        params = {"pagelen": 100}

        while page_url:
            resp = await self._client.get(page_url, params=params)
            self._raise_for_status(resp, f"Bitbucket dir: {dir_path or '/'}")
            data = resp.json()

            for item in data.get("values", []):
                item_type = item.get("type")
                item_path = item.get("path", "")
                if item_type == "commit_file":
                    paths.append(item_path)
                elif item_type == "commit_directory":
                    await self._walk_directory(commit, item_path, paths)

            page_url = data.get("next")
            params = {}  # next URL already includes all params

    async def get_file_content(self, path: str) -> str:
        encoded_path = quote(path, safe="/")
        url = f"{self.api_base}/repositories/{self.owner}/{self.repo}/src/HEAD/{encoded_path}"
        resp = await self._client.get(url)
        self._raise_for_status(resp, f"Bitbucket file: {path}")
        return resp.text

    def _raise_for_status(self, resp, context: str):
        if resp.status_code == 404:
            raise HTTPException(404, f"Not found — {context}")
        if resp.status_code == 429:
            raise HTTPException(429, "Bitbucket rate limit reached. Try again later.")
        resp.raise_for_status()
