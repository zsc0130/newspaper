#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from editorial_ai import (
    infer_section,
    infer_tags,
    infer_topic,
    load_source_as_markdown,
    parse_natural_publish_request,
)
from publish_lib import PublishRequest, normalize_tags, publish_article, publish_issue, split_frontmatter


def normalize_date_token(value: str | None) -> str | None:
    if value == "today":
        return datetime.now().strftime("%Y-%m-%d")
    return value


def build_request(
    input_path: Path,
    *,
    keep_original: bool,
    site_root: Path | None,
    explicit_title: str | None,
    explicit_section: str | None,
    explicit_tags: list[str] | None,
    explicit_topic: str | None,
    explicit_date: str | None,
    featured: bool,
    export_pdf: bool,
) -> PublishRequest:
    markdown_text, source_meta = load_source_as_markdown(input_path, title_override=explicit_title)
    frontmatter, body = split_frontmatter(markdown_text)
    title = explicit_title or str(frontmatter.get("title") or source_meta.get("title") or input_path.stem)
    inferred_section = "research" if source_meta.get("format") == "latex" else infer_section(title, body)
    section = explicit_section or str(frontmatter.get("section") or inferred_section)
    tags = explicit_tags if explicit_tags is not None else normalize_tags(frontmatter.get("tags"))
    if not tags:
        tags = infer_tags(title, body, section)
    topic = explicit_topic or str(frontmatter.get("topic") or infer_topic(tags, section))
    publish_date = explicit_date or (str(frontmatter.get("date")) if frontmatter.get("date") else None)

    return PublishRequest(
        markdown_text=markdown_text,
        input_path=input_path,
        title=title,
        section=section,
        tags=tags,
        publish_date=publish_date,
        featured=featured,
        topic=topic,
        keep_original=keep_original,
        site_root=site_root,
        source_format=str(source_meta.get("format") or "markdown"),
        export_pdf=export_pdf,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish a markdown/LaTeX source from a natural-language instruction")
    parser.add_argument("instruction", nargs="+", help="Natural-language publish instruction")
    parser.add_argument("--site-root", default=None, help="Optional explicit newspaper site root")
    args = parser.parse_args()

    instruction = " ".join(args.instruction).strip()
    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (Path.cwd() / site_root).resolve()

    try:
        parsed = parse_natural_publish_request(instruction, cwd=Path.cwd())
        inputs = parsed["inputs"]
        if not inputs:
            raise ValueError("Could not find a markdown/LaTeX path in the instruction.")

        tags_override = normalize_tags(parsed["tags"]) if parsed.get("tags") else None
        date_override = normalize_date_token(parsed.get("date"))
        requests = [
            build_request(
                input_path=path,
                keep_original=parsed.get("keep_original", True),
                site_root=site_root,
                explicit_title=parsed.get("title") if len(inputs) == 1 else None,
                explicit_section=parsed.get("section"),
                explicit_tags=tags_override,
                explicit_topic=parsed.get("topic"),
                explicit_date=date_override,
                featured=parsed.get("featured", False),
                export_pdf=parsed.get("export_pdf", False) and len(inputs) == 1,
            )
            for path in inputs
        ]

        if parsed.get("issue"):
            result = publish_issue(
                requests=requests,
                title=parsed.get("title"),
                publish_date=date_override,
                featured=parsed.get("featured", False),
                site_root=site_root,
                export_pdf=parsed.get("export_pdf", False),
            )
        else:
            result = publish_article(request=requests[0], run_build=True)

        result["naturalInstruction"] = instruction
        result["parsed"] = {
            "inputs": [str(path) for path in inputs],
            "issue": parsed.get("issue", False),
            "section": parsed.get("section"),
            "tags": tags_override,
            "topic": parsed.get("topic"),
            "featured": parsed.get("featured", False),
            "exportPdf": parsed.get("export_pdf", False),
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc), "instruction": instruction}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
