#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from publish_lib import ENGINE_ROOT, PublishRequest, add_common_arguments, publish_article


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publish a markdown file into newspaper-style Quartz content structure."
    )
    add_common_arguments(parser, include_input=True)
    parser.add_argument(
        "--keep-original",
        action="store_true",
        help="Copy original source markdown into inbox/processed instead of moving it.",
    )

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
        print(
            json.dumps(
                {"ok": False, "error": f"Input markdown not found: {input_path}"},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    try:
        markdown_text = input_path.read_text(encoding="utf-8")
        request = PublishRequest(
            markdown_text=markdown_text,
            input_path=input_path,
            title=args.title,
            section=args.section,
            tags=args.tags,
            publish_date=args.date,
            featured=args.featured,
            topic=args.topic,
            keep_original=args.keep_original,
            site_root=site_root,
            source_format="markdown",
            export_pdf=args.export_pdf,
        )
        result = publish_article(request=request, run_build=True)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
