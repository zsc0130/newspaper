#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from editorial_ai import infer_section, infer_tags, infer_topic, load_source_as_markdown
from publish_lib import PublishRequest, normalize_tags, publish_issue, split_frontmatter


def build_request(input_path: Path, keep_original: bool, site_root: Path | None) -> PublishRequest:
    markdown_text, source_meta = load_source_as_markdown(input_path)
    frontmatter, body = split_frontmatter(markdown_text)
    title = str(frontmatter.get("title") or source_meta.get("title") or input_path.stem)
    inferred_section = "research" if source_meta.get("format") == "latex" else infer_section(title, body)
    section = str(frontmatter.get("section") or inferred_section)
    tags = normalize_tags(frontmatter.get("tags"))
    if not tags:
        tags = infer_tags(title, body, section)
    topic = str(frontmatter.get("topic") or infer_topic(tags, section))

    return PublishRequest(
        markdown_text=markdown_text,
        input_path=input_path,
        title=title,
        section=section,
        tags=tags,
        publish_date=str(frontmatter.get("date") or "") or None,
        featured=False,
        topic=topic,
        keep_original=keep_original,
        site_root=site_root,
        source_format=str(source_meta.get("format") or "markdown"),
        export_pdf=False,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publish multiple markdown/LaTeX files as one curated newspaper issue."
    )
    parser.add_argument("inputs", nargs="+", help="Input markdown/LaTeX files")
    parser.add_argument("--title", default=None, help="Issue title override")
    parser.add_argument("--date", default=None, help="Issue date in YYYY-MM-DD")
    parser.add_argument("--featured", action="store_true", help="Mark the issue as featured")
    parser.add_argument("--site-root", default=None, help="Optional explicit newspaper site root")
    parser.add_argument("--keep-original", action="store_true", help="Copy original sources into inbox/processed instead of moving them")
    parser.add_argument("--move-original", action="store_true", help="Move originals into inbox/processed after publishing")
    parser.add_argument("--export-pdf", action="store_true", help="Also export a printable PDF issue")
    args = parser.parse_args()

    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (Path.cwd() / site_root).resolve()

    resolved_inputs: list[Path] = []
    for raw in args.inputs:
        input_path = Path(raw)
        if not input_path.is_absolute():
            input_path = (Path.cwd() / input_path).resolve()
        if not input_path.exists():
            print(json.dumps({"ok": False, "error": f"Input source not found: {input_path}"}, ensure_ascii=False, indent=2))
            return 1
        resolved_inputs.append(input_path)

    try:
        keep_original = args.keep_original or not args.move_original
        requests = [build_request(path, keep_original=keep_original, site_root=site_root) for path in resolved_inputs]
        result = publish_issue(
            requests=requests,
            title=args.title,
            publish_date=args.date,
            featured=args.featured,
            site_root=site_root,
            export_pdf=args.export_pdf,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
