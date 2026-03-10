#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from publish_lib import ENGINE_ROOT, PublishRequest, add_common_arguments, publish_article


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publish raw text into a markdown article in newspaper-style Quartz site."
    )
    add_common_arguments(parser, include_input=False)
    parser.add_argument("--text", required=True, help="Raw markdown/text content")

    args = parser.parse_args()
    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (Path.cwd() / site_root).resolve()

    title = args.title
    if not title:
        print(json.dumps({"ok": False, "error": "--title is required"}, ensure_ascii=False, indent=2))
        return 1

    markdown_text = f"# {title}\n\n{args.text.strip()}\n"

    try:
        request = PublishRequest(
            markdown_text=markdown_text,
            input_path=None,
            title=title,
            section=args.section,
            tags=args.tags,
            publish_date=args.date,
            featured=args.featured,
            topic=args.topic,
            keep_original=True,
            site_root=site_root,
            source_format="text",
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
