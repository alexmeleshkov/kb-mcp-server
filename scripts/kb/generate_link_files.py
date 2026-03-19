#!/usr/bin/env python3
"""Generate tech.md, features.md, and ui-features.md from meta.yaml + scan.json.

Reads uses: from meta.yaml for tech links.
Reads features/ui_features classification from scan.json for feature links.

Usage:
    python scripts/kb/generate_link_files.py <meta.yaml> <scan.json>
"""
from __future__ import annotations

import json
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


def load_scan_json(scan_path: Path) -> dict:
    return json.loads(scan_path.read_text(encoding="utf-8"))


def generate_tech_md(uses: list[str], project_dir: Path) -> None:
    lines = [
        "# Technology Stack",
        "",
        "> **Purpose**: Link to complete technology documentation in the shared KB.",
        "> This file contains ONLY links. Implementation details are in `docs/kb/technologies/`.",
        "",
    ]

    for tech_id in uses:
        lines.append(f"- **{tech_id}**: [{tech_id}.md](../../technologies/{tech_id}.md)")

    lines.extend(["", "---", ""])

    (project_dir / "tech.md").write_text("\n".join(lines), encoding="utf-8")


def generate_features_md(features: list[str], project_dir: Path) -> None:
    lines = [
        "# Features",
        "",
        "> **Purpose**: Link to complete feature documentation in the shared KB.",
        "> This file contains ONLY links. Implementation details are in `docs/kb/features/`.",
        "",
        "This project implements the following capabilities:",
        "",
    ]

    for feat_id in features:
        lines.append(f"## {feat_id}")
        lines.append(f"Complete implementation patterns: [{feat_id}.md](../../features/{feat_id}.md)")
        lines.append("")

    lines.extend(["---", ""])

    (project_dir / "features.md").write_text("\n".join(lines), encoding="utf-8")


def generate_ui_features_md(ui_features: list[str], project_dir: Path) -> None:
    if not ui_features:
        return

    lines = [
        "# UI Features",
        "",
        "> **Purpose**: Link to UI feature documentation in the shared KB.",
        "> This file contains ONLY links. Layout and visual details are in `docs/kb/features/ui/`.",
        "",
        "This project implements the following UI features:",
        "",
    ]

    for feat_id in ui_features:
        lines.append(f"## {feat_id}")
        lines.append(f"Complete UI patterns: [{feat_id}.md](../../features/ui/{feat_id}.md)")
        lines.append("")

    lines.extend(["---", ""])

    (project_dir / "ui-features.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python scripts/kb/generate_link_files.py <meta.yaml> <scan.json>")
        sys.exit(1)

    meta_path = Path(sys.argv[1])
    scan_path = Path(sys.argv[2])

    if not meta_path.exists():
        print(f"Error: {meta_path} not found")
        sys.exit(1)
    if not scan_path.exists():
        print(f"Error: {scan_path} not found")
        sys.exit(1)

    project_dir = meta_path.parent

    meta = load_meta(meta_path)
    scan = load_scan_json(scan_path)

    uses = meta.get("uses", []) or []
    features = scan.get("features", []) or []
    ui_features = scan.get("ui_features", []) or []

    generate_tech_md(uses, project_dir)
    print(f"  tech.md: {len(uses)} technologies")

    generate_features_md(features, project_dir)
    print(f"  features.md: {len(features)} features")

    generate_ui_features_md(ui_features, project_dir)
    if ui_features:
        print(f"  ui-features.md: {len(ui_features)} UI features")

    print(f"\nLink files generated for {meta.get('id', 'unknown')}")


if __name__ == "__main__":
    main()
