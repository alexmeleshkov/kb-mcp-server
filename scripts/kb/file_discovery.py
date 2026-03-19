#!/usr/bin/env python3
"""
Language-agnostic file discovery and classification for KB extraction.
Scans a project repository, classifies files into tiers, detects frameworks,
and outputs a manifest for downstream agents.

Usage:
    python scripts/kb/file_discovery.py <repo_path> [--output <path>] [--batch-size <n>]
"""

import os
import sys
import json
import math
import argparse
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional


# ---------------------------------------------------------------------------
# Build-artifact / dependency directories — the ONLY things we skip
# ---------------------------------------------------------------------------
IGNORE_DIRS: Set[str] = {
    # Package managers / dependencies
    "node_modules", ".npm", ".yarn", ".pnp",
    "vendor", "bower_components",
    # Python
    "__pycache__", ".venv", "venv", "env", ".eggs", "*.egg-info",
    # Build outputs
    "dist", "build", "out", ".next", ".nuxt", ".output",
    "target",          # Rust / Java / Scala
    "bin", "obj",      # .NET
    "_build",          # Elixir / Erlang
    # VCS / IDE
    ".git", ".svn", ".hg",
    ".idea", ".vscode",
    # Caches / coverage
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "coverage", ".coverage", "htmlcov", ".nyc_output",
    # OS junk
    ".DS_Store", "Thumbs.db",
}

# ---------------------------------------------------------------------------
# Source-code extensions (language-agnostic, broad list)
# ---------------------------------------------------------------------------
SOURCE_EXTENSIONS: Set[str] = {
    # Web / JS ecosystem
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".vue", ".svelte", ".astro",
    # Python
    ".py", ".pyx", ".pxd",
    # Go
    ".go",
    # Rust
    ".rs",
    # Java / Kotlin / Scala
    ".java", ".kt", ".kts", ".scala",
    # C / C++
    ".c", ".h", ".cpp", ".hpp", ".cc", ".cxx",
    # C# / F#
    ".cs", ".fs", ".fsx",
    # Ruby
    ".rb", ".erb",
    # PHP
    ".php",
    # Swift / Objective-C
    ".swift", ".m", ".mm",
    # Elixir / Erlang
    ".ex", ".exs", ".erl",
    # Haskell
    ".hs", ".lhs",
    # Lua
    ".lua",
    # Shell
    ".sh", ".bash", ".zsh",
    # Dart
    ".dart",
    # R
    ".r", ".R",
    # Perl
    ".pl", ".pm",
    # Zig
    ".zig",
    # Nim
    ".nim",
    # CSS / styling (part of the project, not config)
    ".css", ".scss", ".sass", ".less", ".styl",
    # Templates
    ".html", ".htm", ".ejs", ".hbs", ".pug", ".jinja", ".jinja2", ".j2",
    # SQL
    ".sql",
}

# Config / doc extensions → tier3
CONFIG_DOC_EXTENSIONS: Set[str] = {
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".xml", ".properties",
    ".md", ".rst", ".txt", ".adoc",
    ".env", ".env.example", ".env.local",
    ".editorconfig", ".prettierrc", ".eslintrc",
    ".gitignore", ".gitattributes", ".dockerignore",
    ".lock",  # package-lock.json, yarn.lock, etc.
}

# Exact config file names (no extension matching needed)
CONFIG_FILE_NAMES: Set[str] = {
    "Dockerfile", "Makefile", "Rakefile", "Gemfile", "Procfile",
    "Vagrantfile", "Brewfile", "Justfile", "Taskfile",
    "docker-compose.yml", "docker-compose.yaml",
    "docker-compose.override.yml",
    ".babelrc", ".browserslistrc", ".npmrc", ".nvmrc",
    "tsconfig.json", "jsconfig.json",
    "webpack.config.js", "webpack.config.ts",
    "vite.config.js", "vite.config.ts",
    "rollup.config.js", "rollup.config.ts",
    "jest.config.js", "jest.config.ts",
    "vitest.config.js", "vitest.config.ts",
    "next.config.js", "next.config.ts", "next.config.mjs",
    "nuxt.config.js", "nuxt.config.ts",
    "tailwind.config.js", "tailwind.config.ts",
    "postcss.config.js", "postcss.config.ts",
    "babel.config.js", "babel.config.json",
    ".eslintrc.js", ".eslintrc.json", ".eslintrc.yml",
    ".prettierrc.js", ".prettierrc.json", ".prettierrc.yml",
    "pyproject.toml", "setup.py", "setup.cfg",
    "requirements.txt", "Pipfile", "poetry.lock",
    "package.json", "package-lock.json",
    "yarn.lock", "pnpm-lock.yaml",
    "go.mod", "go.sum",
    "Cargo.toml", "Cargo.lock",
    "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle",
    "CMakeLists.txt", "Makefile.am", "configure.ac",
    "mix.exs", "rebar.config",
    "stack.yaml", "cabal.project",
    "pubspec.yaml",
}

# ---------------------------------------------------------------------------
# Tier-2 utility directory names (case-insensitive matching)
# ---------------------------------------------------------------------------
TIER2_DIR_NAMES: Set[str] = {
    "utils", "util", "utilities",
    "helpers", "helper",
    "lib", "libs",
    "common", "shared",
    "middleware", "middlewares",
    "support",
    "tools",
    "internal",  # Go convention — could be tier1, but often utility
}

# ---------------------------------------------------------------------------
# Framework / technology detection
# ---------------------------------------------------------------------------
# Maps: dependency_file → { search_string: technology_name }
FRAMEWORK_INDICATORS: Dict[str, Dict[str, str]] = {
    "package.json": {
        # Frontend
        "\"react\"": "react",
        "\"react-dom\"": "react",
        "\"vue\"": "vue",
        "\"@angular/core\"": "angular",
        "\"svelte\"": "svelte",
        "\"next\"": "nextjs",
        "\"nuxt\"": "nuxtjs",
        "\"astro\"": "astro",
        # Backend (Node)
        "\"express\"": "express",
        "\"fastify\"": "fastify",
        "\"koa\"": "koa",
        "\"nestjs\"": "nestjs",
        "\"@nestjs/core\"": "nestjs",
        # State management
        "\"mobx\"": "mobx",
        "\"redux\"": "redux",
        "\"zustand\"": "zustand",
        # Build
        "\"vite\"": "vite",
        "\"webpack\"": "webpack",
        "\"esbuild\"": "esbuild",
        # Testing
        "\"jest\"": "jest",
        "\"vitest\"": "vitest",
        "\"cypress\"": "cypress",
        "\"playwright\"": "playwright",
        # DB
        "\"prisma\"": "prisma",
        "\"typeorm\"": "typeorm",
        "\"mongoose\"": "mongoose",
        "\"pg\"": "postgresql",
        "\"mysql2\"": "mysql",
        # Styling
        "\"tailwindcss\"": "tailwind",
        "\"styled-components\"": "styled-components",
        # Stripe
        "\"stripe\"": "stripe",
        "\"@stripe/stripe-js\"": "stripe",
    },
    "requirements.txt": {
        "fastapi": "fastapi",
        "flask": "flask",
        "django": "django",
        "streamlit": "streamlit",
        "psycopg2": "postgresql",
        "psycopg": "postgresql",
        "sqlalchemy": "sqlalchemy",
        "pymongo": "mongodb",
        "redis": "redis",
        "celery": "celery",
        "langchain": "langchain",
        "langgraph": "langgraph",
        "openai": "openai",
        "anthropic": "anthropic",
        "sentry-sdk": "sentry",
        "pytest": "pytest",
        "httpx": "httpx",
    },
    "pyproject.toml": {
        "fastapi": "fastapi",
        "flask": "flask",
        "django": "django",
        "sqlalchemy": "sqlalchemy",
        "pytest": "pytest",
    },
    "Cargo.toml": {
        "actix-web": "actix",
        "axum": "axum",
        "tokio": "tokio",
        "serde": "serde",
        "diesel": "diesel",
        "sqlx": "sqlx",
    },
    "go.mod": {
        "gin-gonic/gin": "gin",
        "gorilla/mux": "gorilla-mux",
        "labstack/echo": "echo",
        "gorm.io/gorm": "gorm",
        "database/sql": "database-sql",
    },
    "pom.xml": {
        "spring-boot": "spring-boot",
        "spring-web": "spring",
        "hibernate": "hibernate",
    },
    "build.gradle": {
        "spring-boot": "spring-boot",
        "org.jetbrains.kotlin": "kotlin",
    },
    "Gemfile": {
        "rails": "rails",
        "sinatra": "sinatra",
        "rspec": "rspec",
    },
    "mix.exs": {
        "phoenix": "phoenix",
        "ecto": "ecto",
    },
    "pubspec.yaml": {
        "flutter": "flutter",
    },
}

# ---------------------------------------------------------------------------
# Language detection from dependency files
# ---------------------------------------------------------------------------
LANGUAGE_INDICATORS: Dict[str, str] = {
    "package.json": "javascript",
    "tsconfig.json": "typescript",
    "requirements.txt": "python",
    "pyproject.toml": "python",
    "Pipfile": "python",
    "setup.py": "python",
    "go.mod": "go",
    "Cargo.toml": "rust",
    "pom.xml": "java",
    "build.gradle": "java",
    "build.gradle.kts": "kotlin",
    "Gemfile": "ruby",
    "mix.exs": "elixir",
    "stack.yaml": "haskell",
    "pubspec.yaml": "dart",
    "Package.swift": "swift",
    "composer.json": "php",
}


def should_ignore(path: Path) -> bool:
    """Check if any path component is in the ignore set."""
    return any(part in IGNORE_DIRS for part in path.parts)


def classify_file(file_path: Path, repo_root: Path) -> str:
    """Classify a single file into tier1, tier2, or tier3."""
    rel = file_path.relative_to(repo_root)
    name = file_path.name
    suffix = file_path.suffix.lower()

    # Config file by exact name (catches .eslintrc.cjs, vite.config.js, etc.)
    if name in CONFIG_FILE_NAMES:
        return "tier3"

    # Config-like names: .*rc.*, *.config.*, *.setup.*
    name_lower = name.lower()
    if (
        name_lower.startswith(".")
        and "rc" in name_lower
        or ".config." in name_lower
        or ".setup." in name_lower
    ):
        return "tier3"

    # Config / doc by extension
    if suffix in CONFIG_DOC_EXTENSIONS:
        return "tier3"

    # Source file — check if it's in a utility directory
    if suffix in SOURCE_EXTENSIONS:
        rel_parts_lower = [p.lower() for p in rel.parts[:-1]]  # dirs only
        for part in rel_parts_lower:
            if part in TIER2_DIR_NAMES:
                return "tier2"
        return "tier1"

    # Everything else (binary, images, fonts, etc.) — skip entirely
    return "skip"


def scan_repository(repo_path: Path) -> Tuple[Dict[str, List[str]], Dict[str, int]]:
    """Walk the repo and classify every file."""
    files_by_tier: Dict[str, List[str]] = {
        "tier1": [],
        "tier2": [],
        "tier3": [],
    }
    stats: Dict[str, int] = {
        "total_files": 0,
        "tier1_count": 0,
        "tier2_count": 0,
        "tier3_count": 0,
        "skipped": 0,
    }

    for root, dirs, files in os.walk(repo_path):
        # Prune ignored directories in-place
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]

        root_path = Path(root)
        if should_ignore(root_path.relative_to(repo_path)):
            continue

        for fname in sorted(files):
            file_path = root_path / fname
            rel_path = str(file_path.relative_to(repo_path)).replace("\\", "/")

            tier = classify_file(file_path, repo_path)
            if tier == "skip":
                stats["skipped"] += 1
                continue

            files_by_tier[tier].append(rel_path)
            stats["total_files"] += 1
            stats[f"{tier}_count"] += 1

    return files_by_tier, stats


def detect_languages(repo_path: Path) -> List[str]:
    """Detect programming languages from dependency/config files."""
    languages: List[str] = []
    seen: Set[str] = set()

    for filename, language in LANGUAGE_INDICATORS.items():
        if (repo_path / filename).exists() and language not in seen:
            languages.append(language)
            seen.add(language)

    # Also check for .ts/.tsx files to detect TypeScript even without tsconfig
    if "typescript" not in seen:
        for root, dirs, files in os.walk(repo_path):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            if any(f.endswith((".ts", ".tsx")) for f in files):
                languages.append("typescript")
                break

    return languages


def detect_frameworks(repo_path: Path) -> List[str]:
    """Detect frameworks/technologies from dependency file contents."""
    frameworks: List[str] = []
    seen: Set[str] = set()

    for dep_file, indicators in FRAMEWORK_INDICATORS.items():
        dep_path = repo_path / dep_file
        if not dep_path.exists():
            continue
        try:
            content = dep_path.read_text(encoding="utf-8", errors="ignore")
            for pattern, tech_name in indicators.items():
                if pattern in content and tech_name not in seen:
                    frameworks.append(tech_name)
                    seen.add(tech_name)
        except OSError:
            continue

    return sorted(frameworks)


def read_config_contents(repo_path: Path) -> Dict[str, str]:
    """Read contents of key config files for agent context."""
    config_files = [
        "package.json",
        "requirements.txt",
        "pyproject.toml",
        "go.mod",
        "Cargo.toml",
        "pom.xml",
        "Gemfile",
        "mix.exs",
        "docker-compose.yml",
        "docker-compose.yaml",
        ".env.example",
    ]
    contents: Dict[str, str] = {}
    for name in config_files:
        path = repo_path / name
        if path.exists():
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                # Limit to 500 lines to keep manifest reasonable
                lines = text.splitlines()[:500]
                contents[name] = "\n".join(lines)
            except OSError:
                continue
    return contents


def read_readme(repo_path: Path, max_lines: int = 200) -> Optional[str]:
    """Read README content (first N lines)."""
    for name in ("README.md", "README", "README.rst", "README.txt", "readme.md"):
        path = repo_path / name
        if path.exists():
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                lines = text.splitlines()[:max_lines]
                return "\n".join(lines)
            except OSError:
                continue
    return None


def compute_batches(
    files_by_tier: Dict[str, List[str]], batch_size: int
) -> List[Dict]:
    """Pre-compute batches from tier1 + tier2 files."""
    all_files = files_by_tier["tier1"] + files_by_tier["tier2"]
    num_batches = max(1, math.ceil(len(all_files) / batch_size))

    batches = []
    for i in range(num_batches):
        start = i * batch_size
        end = min(start + batch_size, len(all_files))
        batch_files = all_files[start:end]
        batches.append(
            {
                "batch_id": i + 1,
                "files": batch_files,
                "file_count": len(batch_files),
                "status": "pending",
            }
        )

    return batches


def generate_manifest(
    repo_path: Path, output_path: Path, batch_size: int = 8
) -> None:
    """Generate the complete file manifest."""
    print(f"Scanning repository: {repo_path}")

    if not repo_path.exists():
        print(f"ERROR: Repository path not found: {repo_path}", file=sys.stderr)
        sys.exit(1)

    # Scan and classify
    files_by_tier, stats = scan_repository(repo_path)

    # Detect languages and frameworks
    languages = detect_languages(repo_path)
    frameworks = detect_frameworks(repo_path)

    # Read config contents and README
    config_contents = read_config_contents(repo_path)
    readme = read_readme(repo_path)

    # Pre-compute batches
    batches = compute_batches(files_by_tier, batch_size)

    # Build manifest
    manifest = {
        "project_root": str(repo_path.resolve()).replace("\\", "/"),
        "languages": languages,
        "frameworks": frameworks,
        "files_by_tier": files_by_tier,
        "statistics": stats,
        "batches": batches,
        "batch_size": batch_size,
        "num_batches": len(batches),
        "config_contents": config_contents,
    }
    if readme is not None:
        manifest["readme_content"] = readme

    # Write manifest
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    # Print summary
    print(f"\nFile Discovery Complete:")
    print(f"  Total files: {stats['total_files']}")
    print(f"  Tier 1 (source): {stats['tier1_count']}")
    print(f"  Tier 2 (utilities): {stats['tier2_count']}")
    print(f"  Tier 3 (config/docs): {stats['tier3_count']}")
    print(f"  Skipped (binary/other): {stats['skipped']}")
    print(f"  Languages: {', '.join(languages) if languages else 'unknown'}")
    print(f"  Frameworks: {', '.join(frameworks) if frameworks else 'none detected'}")
    print(f"  Batches: {len(batches)} (batch size: {batch_size})")
    print(f"\nManifest written to: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Discover and classify files in a repository for KB extraction"
    )
    parser.add_argument("repo_path", help="Path to repository to scan")
    parser.add_argument(
        "--output",
        default=".claude/tmp/file-manifest.json",
        help="Output path for manifest JSON (default: .claude/tmp/file-manifest.json)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=8,
        help="Files per batch for agent processing (default: 8)",
    )

    args = parser.parse_args()
    repo_path = Path(args.repo_path).resolve()
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = Path.cwd() / output_path

    generate_manifest(repo_path, output_path, args.batch_size)


if __name__ == "__main__":
    main()
