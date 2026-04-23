"""
Phase 1 tests — input parser, provider detector, SSG detector.
Run with: python test_phase1.py
No server required — tests core logic directly.
"""

from app.core.input_parser import parse_input
from app.core.ssg_detector import detect_ssg
from app.models.schemas import InputType, GitProvider, SSGType

PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"

results = []


def check(label: str, condition: bool):
    status = PASS if condition else FAIL
    print(f"{status}  {label}")
    results.append(condition)


print("\n── Input Parser + Provider Detector ──────────────────────\n")

# GitHub
r = parse_input("https://github.com/facebook/docusaurus")
check("GitHub repo → input_type is git_repo",     r.input_type == InputType.GIT_REPO)
check("GitHub repo → provider is github",          r.provider == GitProvider.GITHUB)
check("GitHub repo → owner extracted",             r.owner == "facebook")
check("GitHub repo → repo extracted",              r.repo == "docusaurus")
check("GitHub repo → api_base correct",            r.api_base == "https://api.github.com")

# GitLab
r = parse_input("https://gitlab.com/inkscape/inkscape")
check("GitLab repo → provider is gitlab",          r.provider == GitProvider.GITLAB)
check("GitLab repo → api_base correct",            r.api_base == "https://gitlab.com/api/v4")

# Bitbucket
r = parse_input("https://bitbucket.org/atlassian/python-bitbucket")
check("Bitbucket repo → provider is bitbucket",    r.provider == GitProvider.BITBUCKET)
check("Bitbucket repo → api_base correct",         r.api_base == "https://api.bitbucket.org/2.0")

# Codeberg
r = parse_input("https://codeberg.org/forgejo/forgejo")
check("Codeberg repo → provider is codeberg",      r.provider == GitProvider.CODEBERG)
check("Codeberg repo → api_base correct",          r.api_base == "https://codeberg.org/api/v1")

# Self-hosted Gitea
r = parse_input("https://git.example.com/owner/myrepo")
check("Gitea (self-hosted) → provider is gitea",   r.provider == GitProvider.GITEA)
check("Gitea (self-hosted) → api_base uses host",  r.api_base == "https://git.example.com/api/v1")

# .git suffix stripped
r = parse_input("https://github.com/owner/repo.git")
check(".git suffix stripped from repo name",        r.repo == "repo")

# No scheme — should still work
r = parse_input("github.com/torvalds/linux")
check("No scheme → still detected as git_repo",    r.input_type == InputType.GIT_REPO)
check("No scheme → owner correct",                 r.owner == "torvalds")

# Trailing slash
r = parse_input("https://github.com/owner/repo/")
check("Trailing slash → repo still extracted",      r.repo == "repo")

# Plain site URLs
r = parse_input("https://docs.python.org")
check("Site URL → input_type is site_url",          r.input_type == InputType.SITE_URL)
check("Site URL → site_url populated",              r.site_url == "https://docs.python.org")
check("Site URL → provider is None",                r.provider is None)

r = parse_input("https://reactjs.org/docs/getting-started.html")
check("Site URL with path → input_type is site_url", r.input_type == InputType.SITE_URL)


print("\n── SSG Detector ───────────────────────────────────────────\n")

# Monorepo: Starlight config lives under docs/ subfolder (like withastro/starlight)
ssg, path = detect_ssg(["docs/astro.config.mjs", "docs/src/content/docs/index.md", "package.json"])
check("Monorepo Starlight → detected",              ssg == SSGType.STARLIGHT)
check("Monorepo Starlight → docs path nested",      path == "docs/src/content/docs")

# Monorepo: Docusaurus under website/
ssg, path = detect_ssg(["website/docusaurus.config.js", "website/docs/intro.md"])
check("Monorepo Docusaurus → detected",             ssg == SSGType.DOCUSAURUS)
check("Monorepo Docusaurus → docs path correct",    path == "website/docs")


# Docusaurus
ssg, path = detect_ssg(["docusaurus.config.js", "docs/intro.md", "src/pages/index.js"])
check("Docusaurus → detected",                      ssg == SSGType.DOCUSAURUS)
check("Docusaurus → docs path is docs/",            path == "docs")

# MkDocs
ssg, path = detect_ssg(["mkdocs.yml", "docs/index.md", "docs/api.md"])
check("MkDocs → detected",                          ssg == SSGType.MKDOCS)
check("MkDocs → docs path is docs/",               path == "docs")

# VitePress
ssg, path = detect_ssg([".vitepress/config.ts", "docs/guide/intro.md"])
check("VitePress → detected",                       ssg == SSGType.VITEPRESS)

# Starlight (Astro with src/content/docs)
ssg, path = detect_ssg(["astro.config.mjs", "src/content/docs/index.md", "package.json"])
check("Starlight → detected (not plain Astro)",     ssg == SSGType.STARLIGHT)
check("Starlight → docs path is src/content/docs",  path == "src/content/docs")

# Plain Astro (no src/content/docs)
ssg, path = detect_ssg(["astro.config.mjs", "src/content/blog/post.md", "package.json"])
check("Plain Astro → detected (not Starlight)",     ssg == SSGType.ASTRO)

# Hugo
ssg, path = detect_ssg(["hugo.toml", "content/posts/hello.md", "layouts/index.html"])
check("Hugo → detected",                            ssg == SSGType.HUGO)
check("Hugo → docs path is content/",              path == "content")

# Jekyll
ssg, path = detect_ssg(["_config.yml", "Gemfile", "_posts/2024-01-01-hello.md"])
check("Jekyll → detected",                          ssg == SSGType.JEKYLL)

# Gatsby
ssg, path = detect_ssg(["gatsby-config.js", "content/docs/intro.md"])
check("Gatsby → detected",                          ssg == SSGType.GATSBY)

# Next.js
ssg, path = detect_ssg(["next.config.js", "docs/getting-started.md", "pages/index.tsx"])
check("Next.js → detected",                         ssg == SSGType.NEXTJS)

# Unknown SSG — falls back to docs folder
ssg, path = detect_ssg(["README.md", "docs/guide.md", "package.json"])
check("Unknown SSG → fallback to docs/",            path == "docs")

# Unknown SSG — no docs folder at all
ssg, path = detect_ssg(["README.md", "src/main.py"])
check("Unknown SSG + no docs folder → path is .",   path == ".")


print("\n───────────────────────────────────────────────────────────")
passed = sum(results)
total = len(results)
color = "\033[92m" if passed == total else "\033[91m"
print(f"{color}{passed}/{total} tests passed\033[0m\n")
