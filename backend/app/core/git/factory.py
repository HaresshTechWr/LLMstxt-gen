from app.models.schemas import GitProvider, DetectResponse
from app.core.git.base import GitClient
from app.core.git.github import GitHubClient
from app.core.git.gitlab import GitLabClient
from app.core.git.bitbucket import BitbucketClient
from app.core.git.gitea import GiteaClient


def get_git_client(detected: DetectResponse) -> GitClient:
    """Return the correct Git client based on detected provider."""
    kwargs = dict(owner=detected.owner, repo=detected.repo, api_base=detected.api_base)

    match detected.provider:
        case GitProvider.GITHUB:
            return GitHubClient(**kwargs)
        case GitProvider.GITLAB:
            return GitLabClient(**kwargs)
        case GitProvider.BITBUCKET:
            return BitbucketClient(**kwargs)
        case GitProvider.CODEBERG | GitProvider.GITEA:
            return GiteaClient(**kwargs)
        case _:
            raise ValueError(f"Unsupported provider: {detected.provider}")
