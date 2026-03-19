#!/usr/bin/env python3
"""Validate scanner-writer output against the KB entity registry.

Checks that all entity IDs in meta.yaml uses: and has: fields actually
exist as files or are explicitly new. Returns exit code 1 on failure.

Usage:
    python scripts/kb/validate_scan.py kb/projects/<project-id>/meta.yaml
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml


def load_meta(meta_path: Path) -> dict:
    text = meta_path.read_text(encoding="utf-8")
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") and ":" not in stripped:
            continue
        lines.append(line)
    return yaml.safe_load("\n".join(lines))


def build_registry(kb_root: Path) -> dict[str, set[str]]:
    """Build registry of all existing entity IDs from the file system."""
    registry = {
        "technologies": set(),
        "features": set(),
        "ui_features": set(),
        "languages": set(),
    }

    tech_dir = kb_root / "technologies"
    if tech_dir.exists():
        for f in tech_dir.glob("*.md"):
            if not f.stem.startswith("_"):
                registry["technologies"].add(f.stem)

    feat_dir = kb_root / "features"
    if feat_dir.exists():
        for f in feat_dir.glob("*.md"):
            if not f.stem.startswith("_"):
                registry["features"].add(f.stem)

    ui_dir = kb_root / "features" / "ui"
    if ui_dir.exists():
        for f in ui_dir.glob("*.md"):
            if not f.stem.startswith("_"):
                registry["ui_features"].add(f.stem)

    lang_dir = kb_root / "languages"
    if lang_dir.exists():
        for f in lang_dir.glob("*.md"):
            if not f.stem.startswith("_"):
                registry["languages"].add(f.stem)

    return registry


def validate(meta_path: Path) -> list[str]:
    """Return list of error messages. Empty = valid."""
    errors: list[str] = []

    project_dir = meta_path.parent
    kb_root = project_dir.parent.parent

    meta = load_meta(meta_path)
    registry = build_registry(kb_root)

    all_known = (
        registry["technologies"]
        | registry["features"]
        | registry["ui_features"]
        | registry["languages"]
    )

    # Check uses: (technologies)
    for tech_id in meta.get("uses", []) or []:
        if tech_id not in registry["technologies"]:
            if tech_id in all_known:
                errors.append(
                    f"uses: '{tech_id}' exists in KB but is not a technology "
                    f"(found in: {_find_category(tech_id, registry)})"
                )
            else:
                errors.append(
                    f"uses: '{tech_id}' — no file kb/technologies/{tech_id}.md "
                    f"(will be created by entity-writer)"
                )

    # Check has: (features + ui features + languages)
    for has_id in meta.get("has", []) or []:
        if has_id in registry["languages"]:
            continue
        if has_id in registry["features"]:
            continue
        if has_id in registry["ui_features"]:
            continue
        if has_id in all_known:
            errors.append(
                f"has: '{has_id}' exists in KB but wrong category "
                f"(found in: {_find_category(has_id, registry)})"
            )
        else:
            errors.append(
                f"has: '{has_id}' — no matching file found "
                f"(will be created by entity-writer)"
            )

    return errors


def _find_category(entity_id: str, registry: dict[str, set[str]]) -> str:
    for cat, ids in registry.items():
        if entity_id in ids:
            return cat
    return "unknown"


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/kb/validate_scan.py <meta.yaml path>")
        sys.exit(1)

    meta_path = Path(sys.argv[1])
    if not meta_path.exists():
        print(f"Error: {meta_path} not found")
        sys.exit(1)

    errors = validate(meta_path)

    kb_root = meta_path.parent.parent.parent
    registry = build_registry(kb_root)

    print(f"Entity registry: "
          f"{len(registry['technologies'])} technologies, "
          f"{len(registry['features'])} features, "
          f"{len(registry['ui_features'])} UI features, "
          f"{len(registry['languages'])} languages")

    if not errors:
        print("Validation PASSED: all entity IDs resolve to existing files.")
        sys.exit(0)
    else:
        print(f"\nValidation found {len(errors)} issue(s):\n")
        for err in errors:
            print(f"  - {err}")

        hard = [e for e in errors if "will be created" not in e]
        soft = [e for e in errors if "will be created" in e]

        if hard:
            print(f"\n{len(hard)} ERROR(s) — these IDs don't match any KB entity:")
            for e in hard:
                print(f"  ✗ {e}")
            sys.exit(1)
        else:
            print(f"\n{len(soft)} new entity ID(s) — entity-writer will create these files.")
            sys.exit(0)


if __name__ == "__main__":
    main()
