from abc import ABC, abstractmethod
import httpx


class GitClient(ABC):
    """Abstract base for all Git provider clients."""

    def __init__(self, owner: str, repo: str, api_base: str):
        self.owner = owner
        self.repo = repo
        self.api_base = api_base
        self._client = httpx.AsyncClient(
            timeout=20.0,
            headers=self._default_headers(),
            follow_redirects=True,
        )

    def _default_headers(self) -> dict:
        return {"Accept": "application/json"}

    @abstractmethod
    async def get_file_tree(self) -> list[str]:
        """Return a flat list of all file paths in the repo root."""
        ...

    @abstractmethod
    async def get_file_content(self, path: str) -> str:
        """Return the raw text content of a file by path."""
        ...

    async def close(self):
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()
