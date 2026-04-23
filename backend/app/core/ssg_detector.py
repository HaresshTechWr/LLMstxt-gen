from app.models.schemas import SSGType

# Each entry: (SSGType, [config file patterns that confirm it], default docs path)
# Patterns are matched against filenames present in the repo root.
# Order matters — more specific checks come first (e.g. Starlight before Astro).

SSG_RULES: list[tuple[SSGType, list[str], str]] = [
    # Starlight is an Astro integration — detect before generic Astro
    # Starlight projects have astro.config.* AND src/content/docs/
    (SSGType.STARLIGHT,      ["astro.config.mjs", "astro.config.ts", "astro.config.js"], "src/content/docs"),
    (SSGType.DOCUSAURUS,     ["docusaurus.config.js", "docusaurus.config.ts", "docusaurus.config.cjs"], "docs"),
    (SSGType.MKDOCS,         ["mkdocs.yml", "mkdocs.yaml"], "docs"),
    (SSGType.VITEPRESS,      [".vitepress/config.ts", ".vitepress/config.js", ".vitepress/config.mts"], "docs"),
    (SSGType.ASTRO,          ["astro.config.mjs", "astro.config.ts", "astro.config.js"], "src/content"),
    (SSGType.HUGO,           ["hugo.toml", "hugo.yaml", "hugo.json"], "content"),
    (SSGType.JEKYLL,         ["_config.yml", "_config.yaml"], "_docs"),
    (SSGType.GATSBY,         ["gatsby-config.js", "gatsby-config.ts", "gatsby-config.mjs"], "content"),
    (SSGType.NEXTJS,         ["next.config.js", "next.config.ts", "next.config.mjs"], "docs"),
]

# Docs folder fallback candidates (checked in order if default not found)
DOCS_FOLDER_CANDIDATES = ["docs", "documentation", "content", "pages", "src/pages", "src/content"]


# Sub-folders where SSG config may live in monorepos (e.g. withastro/starlight has docs/astro.config.mjs)
MONOREPO_PREFIXES = ["docs", "website", "documentation", "site", "www"]


def detect_ssg(file_list: list[str]) -> tuple[SSGType, str]:
    """
    Given a flat list of file paths from a repo root,
    return the detected SSG type and the most likely docs folder path.

    Handles both root-level configs and monorepo layouts where the SSG
    config lives one level deep (e.g. docs/astro.config.mjs).
    """
    file_set = set(file_list)

    # Try root-level detection first, then monorepo sub-folders
    for prefix in ["", *MONOREPO_PREFIXES]:
        result = _detect_with_prefix(file_set, prefix)
        if result:
            return result

    # No known SSG detected
    docs_path = _resolve_docs_path(file_set, "docs")
    return SSGType.UNKNOWN, docs_path


def _detect_with_prefix(file_set: set[str], prefix: str) -> tuple[SSGType, str] | None:
    """Run SSG rules against files under `prefix` (empty = repo root)."""
    def scoped(path: str) -> str:
        return f"{prefix}/{path}" if prefix else path

    # For Starlight/Astro disambiguation, check relative to the prefix
    starlight_docs = scoped("src/content/docs")
    has_starlight_docs = _has_path(file_set, starlight_docs)

    for ssg, config_files, default_docs_path in SSG_RULES:
        scoped_configs = [scoped(f) for f in config_files]
        if not any(f in file_set or _has_path(file_set, f) for f in scoped_configs):
            continue

        # Disambiguate Starlight vs Astro
        if ssg == SSGType.STARLIGHT and not has_starlight_docs:
            continue
        if ssg == SSGType.ASTRO and has_starlight_docs:
            continue

        resolved_default = scoped(default_docs_path) if prefix else default_docs_path
        docs_path = _resolve_docs_path(file_set, resolved_default, prefix)
        return ssg, docs_path

    return None


def _has_path(file_set: set[str], path: str) -> bool:
    """Check if any file starts with the given path prefix."""
    prefix = path.rstrip("/") + "/"
    return any(f == path or f.startswith(prefix) for f in file_set)


def _resolve_docs_path(file_set: set[str], preferred: str, prefix: str = "") -> str:
    """Return preferred path if it exists, otherwise first matching candidate."""
    if _has_path(file_set, preferred):
        return preferred
    candidates = (
        [f"{prefix}/{c}" for c in DOCS_FOLDER_CANDIDATES] if prefix
        else DOCS_FOLDER_CANDIDATES
    )
    for candidate in candidates:
        if _has_path(file_set, candidate):
            return candidate
    return prefix if prefix else "."
