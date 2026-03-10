#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from publish_lib import (
    ENGINE_ROOT,
    export_article_pdf,
    export_issue_pdf,
    issue_metadata_from_file,
    article_metadata_from_file,
    make_site_paths,
)


def resolve_content_path(paths, value: str) -> Path:
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate.resolve()
    if value.startswith("content/"):
        return (paths.root / value).resolve()
    return (paths.content / value).resolve()


def latest_issue_path(paths) -> Path | None:
    issue_files = sorted([path for path in paths.issues.rglob("*.md") if path.name != "index.md"], reverse=True)
    return issue_files[0] if issue_files else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Export an existing article or issue to PDF")
    parser.add_argument("--article", default=None, help="Article markdown path or content-relative path")
    parser.add_argument("--issue", default=None, help="Issue markdown path or content-relative path")
    parser.add_argument("--latest-issue", action="store_true", help="Export the latest generated issue to PDF")
    parser.add_argument("--site-root", default=None, help="Newspaper site root")
    args = parser.parse_args()

    site_root = Path(args.site_root).resolve() if args.site_root else ENGINE_ROOT
    paths = make_site_paths(site_root)

    try:
        if args.article:
            article_path = resolve_content_path(paths, args.article)
            if not article_path.exists():
                raise FileNotFoundError(f"Article not found: {article_path}")
            result = export_article_pdf(paths, article_path, article_metadata_from_file(paths, article_path))
        elif args.issue or args.latest_issue:
            issue_path = resolve_content_path(paths, args.issue) if args.issue else latest_issue_path(paths)
            if issue_path is None or not issue_path.exists():
                raise FileNotFoundError("No issue found to export.")
            result = export_issue_pdf(paths, issue_path, issue_metadata_from_file(paths, issue_path))
        else:
            raise ValueError("Use --article, --issue, or --latest-issue.")

        print(json.dumps({"ok": True, "pdf": result, "siteRoot": str(paths.root)}, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
