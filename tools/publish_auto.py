#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from editorial_ai import infer_section, infer_tags, infer_topic, load_source_as_markdown
from publish_lib import ENGINE_ROOT, PublishRequest, normalize_tags, parse_bool, publish_article, split_frontmatter


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publish a markdown or LaTeX file with auto-inferred section/tags/topic into a per-project newspaper site."
    )
    parser.add_argument("input", help="Markdown/LaTeX file path to publish")
    parser.add_argument(
        "--move-original",
        action="store_true",
        help="Move the original file into the target newspaper archive instead of keeping it in place.",
    )
    parser.add_argument("--site-root", default=None, help="Optional explicit newspaper site root")
    parser.add_argument("--export-pdf", action="store_true", help="Also export a printable PDF edition for the published article")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = (Path.cwd() / input_path).resolve()

    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (ENGINE_ROOT / site_root).resolve()

    if not input_path.exists():
        print(
            json.dumps(
                {"ok": False, "error": f"Input source not found: {input_path}"},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    try:
        markdown_text, source_meta = load_source_as_markdown(input_path)
        frontmatter, body = split_frontmatter(markdown_text)
        title = str(frontmatter.get("title") or source_meta.get("title") or input_path.stem)
        inferred_section = "research" if source_meta.get("format") == "latex" else infer_section(title, body)
        section = str(frontmatter.get("section") or inferred_section)
        tags_list = normalize_tags(frontmatter.get("tags"))
        if not tags_list:
            tags_list = infer_tags(title, body, section)
        topic = str(frontmatter.get("topic") or infer_topic(tags_list, section))

        request = PublishRequest(
            markdown_text=markdown_text,
            input_path=input_path,
            title=title,
            section=section,
            tags=tags_list,
            publish_date=str(frontmatter.get("date")) if frontmatter.get("date") else None,
            featured=parse_bool(frontmatter.get("featured", False)),
            topic=topic,
            keep_original=not args.move_original,
            site_root=site_root,
            source_format=str(source_meta.get("format") or "markdown"),
            export_pdf=args.export_pdf,
        )
        result = publish_article(request=request, run_build=True)
        result["autoInferred"] = {
            "section": section,
            "tags": tags_list,
            "topic": topic,
            "sourceFormat": source_meta.get("format") or "markdown",
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
