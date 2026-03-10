#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from editorial_ai import infer_section, infer_tags, infer_topic, load_source_as_markdown
from publish_lib import PublishRequest, normalize_tags, publish_article, split_frontmatter


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publish a LaTeX source file into a newspaper-style Quartz article."
    )
    parser.add_argument("--input", required=True, help="Path to LaTeX file")
    parser.add_argument("--section", default=None, help="Section name, e.g. research")
    parser.add_argument("--tags", default=None, help="Comma-separated tags")
    parser.add_argument("--title", default=None, help="Override title")
    parser.add_argument("--date", default=None, help="Publish date in YYYY-MM-DD")
    parser.add_argument("--featured", action="store_true", help="Mark as featured article")
    parser.add_argument("--topic", default=None, help="Topic name override")
    parser.add_argument("--site-root", default=None, help="Optional explicit newspaper site root")
    parser.add_argument("--keep-original", action="store_true", help="Copy original tex into inbox/processed instead of moving it")
    parser.add_argument("--export-pdf", action="store_true", help="Also export a printable PDF")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = (Path.cwd() / input_path).resolve()

    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (Path.cwd() / site_root).resolve()

    if not input_path.exists():
        print(json.dumps({"ok": False, "error": f"Input LaTeX file not found: {input_path}"}, ensure_ascii=False, indent=2))
        return 1

    try:
        markdown_text, source_meta = load_source_as_markdown(input_path, title_override=args.title)
        frontmatter, body = split_frontmatter(markdown_text)
        title = args.title or str(frontmatter.get("title") or source_meta.get("title") or input_path.stem)
        default_section = "research" if source_meta.get("format") == "latex" else infer_section(title, body)
        section = args.section or str(frontmatter.get("section") or default_section)
        tags = normalize_tags(args.tags) if args.tags is not None else normalize_tags(frontmatter.get("tags"))
        if not tags:
            tags = infer_tags(title, body, section)
        topic = args.topic or str(frontmatter.get("topic") or infer_topic(tags, section))

        request = PublishRequest(
            markdown_text=markdown_text,
            input_path=input_path,
            title=title,
            section=section,
            tags=tags,
            publish_date=args.date,
            featured=args.featured,
            topic=topic,
            keep_original=args.keep_original,
            site_root=site_root,
            source_format="latex",
            export_pdf=args.export_pdf,
        )
        result = publish_article(request=request, run_build=True)
        result["autoInferred"] = {
            "section": section,
            "tags": tags,
            "topic": topic,
            "sourceFormat": "latex",
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
