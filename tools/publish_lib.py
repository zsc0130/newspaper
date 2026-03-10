#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import unicodedata
from urllib.parse import urlsplit, urlunsplit
from dataclasses import dataclass
from datetime import date, datetime
from html import escape as html_escape
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

ENGINE_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SECTIONS = {
    "learning": "Learning section for notes, course takeaways, and concept explainers.",
    "coding": "Coding section for engineering logs, code walkthroughs, and tooling notes.",
    "research": "Research section for paper readings, experiments, and hypotheses.",
    "notes": "General notes section for short memos and quick captures.",
}

DEFAULT_TOPICS = {
    "rl": "Reinforcement learning topic hub.",
    "llm": "Large language model topic hub.",
    "engineering": "Engineering practices, systems, and operations topic hub.",
}


@dataclass
class PublishRequest:
    markdown_text: str
    input_path: Path | None = None
    title: str | None = None
    section: str | None = None
    tags: str | list[str] | None = None
    publish_date: str | None = None
    featured: bool = False
    topic: str | None = None
    keep_original: bool = False
    site_root: Path | None = None
    source_format: str = "markdown"
    export_pdf: bool = False


@dataclass(frozen=True)
class SitePaths:
    root: Path
    content: Path
    articles: Path
    issues: Path
    sections: Path
    topics: Path
    generated: Path
    inbox_processed: Path
    output: Path
    pdf_output: Path


def make_site_paths(root: Path) -> SitePaths:
    root = root.resolve()
    content = root / "content"
    return SitePaths(
        root=root,
        content=content,
        articles=content / "articles",
        issues=content / "issues",
        sections=content / "sections",
        topics=content / "topics",
        generated=content / "_generated",
        inbox_processed=root / "inbox" / "processed",
        output=root / "public",
        pdf_output=root / "output" / "pdf",
    )


def detect_project_root(path: Path) -> Path:
    candidate = path if path.is_dir() else path.parent
    try:
        process = subprocess.run(
            ["git", "-C", str(candidate), "rev-parse", "--show-toplevel"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if process.returncode == 0:
            root = process.stdout.strip()
            if root:
                return Path(root)
    except Exception:
        pass

    return candidate.resolve()


def default_site_root_for_input(input_path: Path | None) -> Path:
    if input_path is None:
        return ENGINE_ROOT

    resolved = input_path.resolve()
    try:
        resolved.relative_to(ENGINE_ROOT)
        return ENGINE_ROOT
    except ValueError:
        project_root = detect_project_root(resolved)
        return project_root / "newspaper"


def ensure_site_skeleton(paths: SitePaths) -> None:
    paths.articles.mkdir(parents=True, exist_ok=True)
    paths.issues.mkdir(parents=True, exist_ok=True)
    paths.sections.mkdir(parents=True, exist_ok=True)
    paths.topics.mkdir(parents=True, exist_ok=True)
    paths.generated.mkdir(parents=True, exist_ok=True)
    paths.inbox_processed.mkdir(parents=True, exist_ok=True)
    paths.pdf_output.mkdir(parents=True, exist_ok=True)

    ensure_index_page(paths)
    ensure_issue_landing_page(paths)

    for section, description in DEFAULT_SECTIONS.items():
        ensure_section_page(paths, section, description)

    for topic, description in DEFAULT_TOPICS.items():
        ensure_topic_page(paths, topic, description)

    # Always keep generated json files present so Quartz build is resilient.
    defaults = {
        "latest.json": {"generatedAt": "", "items": []},
        "archives.json": {"generatedAt": "", "entries": [], "years": []},
        "tags.json": {"generatedAt": "", "tags": []},
        "sections.json": {"generatedAt": "", "sections": []},
        "featured.json": {"generatedAt": "", "items": []},
        "issues.json": {"generatedAt": "", "items": []},
    }

    for filename, payload in defaults.items():
        output_path = paths.generated / filename
        if not output_path.exists():
            output_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )


def ensure_index_page(paths: SitePaths) -> None:
    index_path = paths.content / "index.md"
    if index_path.exists():
        return

    index_path.write_text(
        """---
title: "AI Markdown Newspaper"
description: "AI-ready publishing homepage."
---

Daily auto-generated newspaper homepage.
""",
        encoding="utf-8",
    )


def ensure_issue_landing_page(paths: SitePaths) -> None:
    index_path = paths.issues / "index.md"
    if index_path.exists():
        return

    index_path.write_text(
        """---
title: "Editions"
description: "Collected newspaper issues and curated editions."
slug: "issues"
---

Collected newspaper issues and curated editions.
""",
        encoding="utf-8",
    )


def ensure_section_page(paths: SitePaths, section: str, description: str | None = None) -> Path:
    safe_section = normalize_taxonomy_name(section, fallback="notes")
    path = paths.sections / f"{safe_section}.md"
    if path.exists():
        return path

    section_title = title_case_taxonomy(safe_section)
    body_description = description or f"{section_title} section index."
    content = (
        "---\n"
        f"title: \"{section_title}\"\n"
        f"description: \"{escape_yaml(body_description)}\"\n"
        "tags:\n"
        f"  - section/{safe_section}\n"
        f"slug: \"sections/{safe_section}\"\n"
        "---\n\n"
        f"{body_description}\n"
    )
    path.write_text(content, encoding="utf-8")
    return path


def ensure_topic_page(paths: SitePaths, topic: str, description: str | None = None) -> Path:
    safe_topic = normalize_taxonomy_name(topic, fallback="general")
    path = paths.topics / f"{safe_topic}.md"
    if path.exists():
        return path

    topic_title = title_case_taxonomy(safe_topic)
    body_description = description or f"{topic_title} topic index."
    content = (
        "---\n"
        f"title: \"{topic_title}\"\n"
        f"description: \"{escape_yaml(body_description)}\"\n"
        "tags:\n"
        f"  - topic/{safe_topic}\n"
        f"slug: \"topics/{safe_topic}\"\n"
        "---\n\n"
        f"{body_description}\n"
    )
    path.write_text(content, encoding="utf-8")
    return path


def render_collection_page(
    *,
    title: str,
    description: str,
    slug: str,
    taxonomy_tag: str,
    items: list[dict[str, Any]],
) -> str:
    lines = [
        "---",
        f'title: "{escape_yaml(title)}"',
        f'description: "{escape_yaml(description)}"',
        "tags:",
        f"  - {taxonomy_tag}",
        f'slug: "{escape_yaml(slug)}"',
        "---",
        "",
        description,
        "",
        "## Articles",
        "",
    ]

    if not items:
        lines.append("No published articles yet.")
    else:
        for item in items:
            lines.append(
                f'- {item["date"]} - [{item["title"]}](../{item["slugPath"]})'
            )

    lines.append("")
    return "\n".join(lines)


def sync_section_collection_page(paths: SitePaths, section: str, items: list[dict[str, Any]]) -> None:
    safe_section = normalize_taxonomy_name(section, fallback="notes")
    path = paths.sections / f"{safe_section}.md"
    existing_description = DEFAULT_SECTIONS.get(
        safe_section,
        f"{title_case_taxonomy(safe_section)} section landing page.",
    )
    if path.exists():
        frontmatter, _body = split_frontmatter(path.read_text(encoding="utf-8"))
        existing_description = str(frontmatter.get("description") or existing_description)

    content = render_collection_page(
        title=title_case_taxonomy(safe_section),
        description=existing_description,
        slug=f"sections/{safe_section}",
        taxonomy_tag=f"section/{safe_section}",
        items=items,
    )
    path.write_text(content, encoding="utf-8")


def sync_topic_collection_page(paths: SitePaths, topic: str, items: list[dict[str, Any]]) -> None:
    safe_topic = normalize_taxonomy_name(topic, fallback="general")
    path = paths.topics / f"{safe_topic}.md"
    existing_description = DEFAULT_TOPICS.get(
        safe_topic,
        f"{title_case_taxonomy(safe_topic)} topic landing page.",
    )
    if path.exists():
        frontmatter, _body = split_frontmatter(path.read_text(encoding="utf-8"))
        existing_description = str(frontmatter.get("description") or existing_description)

    content = render_collection_page(
        title=title_case_taxonomy(safe_topic),
        description=existing_description,
        slug=f"topics/{safe_topic}",
        taxonomy_tag=f"topic/{safe_topic}",
        items=items,
    )
    path.write_text(content, encoding="utf-8")


def sync_issue_collection_page(paths: SitePaths, items: list[dict[str, Any]]) -> None:
    path = paths.issues / "index.md"
    description = "Collected newspaper issues and curated editions."
    if path.exists():
        frontmatter, _body = split_frontmatter(path.read_text(encoding="utf-8"))
        description = str(frontmatter.get("description") or description)

    content = render_collection_page(
        title="Editions",
        description=description,
        slug="issues",
        taxonomy_tag="editions",
        items=items,
    )
    path.write_text(content, encoding="utf-8")


def split_frontmatter(markdown_text: str) -> tuple[dict[str, Any], str]:
    text = markdown_text.replace("\r\n", "\n").lstrip("\ufeff")
    if not text.startswith("---\n"):
        return {}, text

    lines = text.split("\n")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return {}, text

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    frontmatter = parse_simple_yaml(fm_lines)
    return frontmatter, body


def parse_simple_yaml(lines: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        i += 1

        if not line.strip() or line.strip().startswith("#"):
            continue

        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not match:
            continue

        key = match.group(1).strip()
        value = match.group(2).strip()

        if value == "":
            items: list[Any] = []
            while i < len(lines):
                list_line = lines[i]
                if re.match(r"^\s*-\s+", list_line):
                    item_text = re.sub(r"^\s*-\s+", "", list_line).strip()
                    items.append(parse_scalar(item_text))
                    i += 1
                    continue
                if not list_line.strip():
                    i += 1
                    continue
                break

            data[key] = items
            continue

        data[key] = parse_scalar(value)

    return data


def parse_scalar(value: str) -> Any:
    text = value.strip()
    if not text:
        return ""

    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        text = text[1:-1]

    lowered = text.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False

    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(x.strip()) for x in inner.split(",") if x.strip()]

    return text


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "y", "on"}:
            return True
        if lowered in {"0", "false", "no", "n", "off"}:
            return False
    return default


def normalize_tags(raw_tags: str | list[str] | Any) -> list[str]:
    if raw_tags is None:
        return []

    if isinstance(raw_tags, list):
        candidates = [str(x) for x in raw_tags]
    elif isinstance(raw_tags, str):
        candidates = [x.strip() for x in raw_tags.split(",") if x.strip()]
    else:
        candidates = [str(raw_tags)]

    cleaned: list[str] = []
    seen: set[str] = set()
    for tag in candidates:
        normalized = normalize_taxonomy_name(tag, fallback="")
        if not normalized:
            continue
        if normalized in seen:
            continue
        cleaned.append(normalized)
        seen.add(normalized)
    return cleaned


def normalize_taxonomy_name(value: str | None, fallback: str) -> str:
    if value is None:
        return fallback

    s = str(value).strip().lower()
    if not s:
        return fallback

    s = s.replace("_", "-")
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"[^\w\-/\u4e00-\u9fff]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or fallback


def title_case_taxonomy(value: str) -> str:
    chunks = [x for x in value.replace("/", " ").split("-") if x]
    if not chunks:
        return "Untitled"
    return " ".join(x.capitalize() for x in chunks)


def parse_date_input(raw_date: str | None) -> date:
    if not raw_date:
        return datetime.now().date()

    text = raw_date.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    raise ValueError(f"Invalid date: {raw_date}. Expected YYYY-MM-DD.")


def extract_first_heading(markdown_body: str) -> str | None:
    for line in markdown_body.splitlines():
        if re.match(r"^#\s+", line):
            return re.sub(r"^#\s+", "", line).strip()
    return None


def strip_markdown(markdown_body: str) -> str:
    text = markdown_body
    text = re.sub(r"```[\s\S]*?```", " ", text)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^\)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^\)]*\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s{0,3}>\s?", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*|__|\*|_", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_description(markdown_body: str, min_len: int = 120, max_len: int = 180) -> str:
    plain = strip_markdown(markdown_body)
    if not plain:
        return "Auto generated article description."

    if len(plain) <= max_len:
        return plain

    cut = plain[:max_len]
    last_break = max(cut.rfind(" "), cut.rfind("。"), cut.rfind("，"), cut.rfind(".") )
    if last_break >= min_len:
        cut = cut[:last_break]
    return cut.rstrip(" ,.;") + "..."


def clean_priority_marker(text: str) -> tuple[str, int | None]:
    match = re.match(r"^\[(P[1-3])\]\s*(.+)$", text.strip(), flags=re.IGNORECASE)
    if not match:
        return text.strip(), None

    priority = {"P1": 18, "P2": 10, "P3": 2}[match.group(1).upper()]
    return match.group(2).strip(), priority


def parse_newspaper_blocks(markdown_body: str) -> tuple[str, list[dict[str, Any]]]:
    intro_lines: list[str] = []
    blocks: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in markdown_body.splitlines():
        line = raw_line.rstrip()

        if re.match(r"^#\s+", line):
            continue

        heading = re.match(r"^(##)\s+(.+)$", line)
        if heading:
            if current is not None:
                blocks.append(current)
            cleaned_title, manual_priority = clean_priority_marker(heading.group(2))
            current = {
                "title": cleaned_title,
                "manualPriority": manual_priority,
                "lines": [],
            }
            continue

        if current is None:
            intro_lines.append(line)
        else:
            current["lines"].append(line)

    if current is not None:
        blocks.append(current)

    intro_text = "\n".join(intro_lines).strip()
    if not blocks and intro_text:
        blocks.append({"title": "Main Story", "manualPriority": None, "lines": intro_lines[:]})

    return intro_text, blocks


def score_newspaper_block(block: dict[str, Any], order: int) -> int:
    title = str(block.get("title", ""))
    body = "\n".join(block.get("lines", []))
    text = f"{title} {body}".lower()

    score = max(0, 12 - order)
    manual_priority = block.get("manualPriority")
    if isinstance(manual_priority, int):
        score += manual_priority

    strong_keywords = [
        "核心",
        "本质",
        "关键",
        "结论",
        "贡献",
        "研究问题",
        "主线",
        "headline",
        "core",
        "problem",
        "why",
    ]
    medium_keywords = [
        "挑战",
        "方法",
        "验证",
        "结果",
        "总结",
        "下一步",
        "challenge",
        "method",
        "result",
        "summary",
    ]
    low_keywords = [
        "背景",
        "引言",
        "概述",
        "诊断",
        "附录",
        "background",
        "intro",
        "overview",
    ]

    for keyword in strong_keywords:
        if keyword in text:
            score += 10

    for keyword in medium_keywords:
        if keyword in text:
            score += 5

    for keyword in low_keywords:
        if keyword in text:
            score -= 3

    score += min(len(strip_markdown(body)) // 120, 6)
    return score


def estimate_reading_time(markdown_body: str) -> int:
    plain = strip_markdown(markdown_body)
    if not plain:
        return 1
    word_like = re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9_]+", plain)
    units = len(word_like)
    return max(1, math.ceil(units / 260))


def build_editorial_layout(path: Path, meta: dict[str, Any]) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    frontmatter, body = split_frontmatter(raw)
    intro_text, blocks = parse_newspaper_blocks(body)
    lead_source = intro_text
    if not lead_source and blocks:
        lead_source = "\n".join(blocks[0].get("lines", []))
    deck = extract_description(lead_source or body, min_len=50, max_len=150)
    if not deck and frontmatter.get("description"):
        deck = str(frontmatter.get("description"))

    ranked_blocks: list[dict[str, Any]] = []
    for index, block in enumerate(blocks):
        summary = extract_description("\n".join(block.get("lines", [])) or intro_text or body, min_len=60, max_len=150)
        score = score_newspaper_block(block, index)
        ranked_blocks.append(
            {
                "title": block.get("title") or f"Section {index + 1}",
                "summary": summary,
                "score": score,
                "size": "brief",
            }
        )

    ranked_blocks.sort(key=lambda item: item["score"], reverse=True)
    for index, block in enumerate(ranked_blocks):
        if index == 0:
            block["size"] = "lead"
        elif index < 3:
            block["size"] = "feature"
        else:
            block["size"] = "brief"

    key_points = [block["title"] for block in ranked_blocks[:4]]
    highlights = [block["summary"] for block in ranked_blocks[:3]]

    features = [block for block in ranked_blocks if block["size"] == "feature"][:2]
    briefs = [block for block in ranked_blocks if block["size"] == "brief"][:5]
    reading_time = estimate_reading_time(body)
    why_it_matters = extract_description(lead_source or body, min_len=70, max_len=170)
    lead_block = ranked_blocks[0] if ranked_blocks else None
    takeaway_candidates = [
        lead_block.get("summary") if lead_block else "",
        *highlights,
        *key_points,
    ]
    takeaways = []
    for item in takeaway_candidates:
        if not item:
            continue
        normalized = str(item).strip()
        if normalized and normalized not in takeaways:
            takeaways.append(normalized)
        if len(takeaways) >= 4:
            break

    editor_note = (
        f"Editor prioritized '{ranked_blocks[0]['title']}' as the main lead and kept "
        f"{len(features)} feature block(s) plus {len(briefs)} brief block(s) for fast scanning."
        if ranked_blocks
        else "Editor prepared a single-column lead because the source reads as one continuous story."
    )
    priority_map = [
        {
            "title": block["title"],
            "score": block["score"],
            "size": block["size"],
            "rank": index + 1,
        }
        for index, block in enumerate(ranked_blocks)
    ]

    return {
        "title": meta["title"],
        "deck": deck,
        "date": meta["date"],
        "section": meta["section"],
        "topic": meta["topic"],
        "tags": meta["tags"],
        "slugPath": meta["slugPath"],
        "url": meta["url"],
        "lead": ranked_blocks[0] if ranked_blocks else None,
        "features": features,
        "briefs": briefs,
        "highlights": highlights,
        "keyPoints": key_points,
        "takeaways": takeaways,
        "whyItMatters": why_it_matters,
        "editorNote": editor_note,
        "priorityMap": priority_map,
        "readingTimeMinutes": reading_time,
        "intro": extract_description(intro_text or body, min_len=80, max_len=220),
        "source": meta["source"],
        "sourceFormat": meta.get("sourceFormat", "markdown"),
    }


def slug_fragment(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower().strip()
    ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text)
    ascii_text = re.sub(r"-+", "-", ascii_text).strip("-")
    if ascii_text:
        return ascii_text[:72]

    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:12]
    return f"article-{digest}"


def sanitize_slug(raw_slug: str) -> str:
    candidate = raw_slug.strip().strip("/")
    if not candidate:
        return ""

    last_segment = candidate.split("/")[-1]
    cleaned = slug_fragment(last_segment)
    return cleaned


def infer_topic(topic: str | None, tags: list[str], section: str) -> str:
    if topic:
        return normalize_taxonomy_name(topic, fallback=section)

    if tags:
        return tags[0]

    return section


def resolve_unique_slug(target_dir: Path, desired_slug: str) -> tuple[str, bool]:
    slug = desired_slug
    file_path = target_dir / f"{slug}.md"
    if not file_path.exists():
        return slug, False

    suffix = 2
    while True:
        candidate = f"{desired_slug}-{suffix}"
        file_path = target_dir / f"{candidate}.md"
        if not file_path.exists():
            return candidate, True
        suffix += 1


def escape_yaml(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def render_frontmatter(frontmatter: dict[str, Any]) -> str:
    lines = ["---"]
    ordered_keys = [
        "title",
        "description",
        "date",
        "tags",
        "section",
        "topic",
        "slug",
        "sourceFormat",
        "featured",
        "draft",
    ]

    for key in ordered_keys:
        value = frontmatter.get(key)
        if key == "tags":
            if value:
                lines.append("tags:")
                for tag in value:
                    lines.append(f"  - {tag}")
            else:
                lines.append("tags: []")
            continue

        if isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        else:
            lines.append(f'{key}: "{escape_yaml(str(value))}"')

    lines.append("---")
    return "\n".join(lines)


def render_issue_frontmatter(frontmatter: dict[str, Any]) -> str:
    lines = ["---"]
    ordered_keys = [
        "title",
        "description",
        "date",
        "tags",
        "slug",
        "featured",
        "draft",
        "articles",
    ]

    for key in ordered_keys:
        value = frontmatter.get(key)
        if key in {"tags", "articles"}:
            if value:
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {item}")
            else:
                lines.append(f"{key}: []")
            continue

        if isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        else:
            lines.append(f'{key}: "{escape_yaml(str(value))}"')

    lines.append("---")
    return "\n".join(lines)


def to_display_path(path: Path, site_root: Path) -> str:
    try:
        return str(path.relative_to(site_root))
    except ValueError:
        return str(path)


def archive_original_input(
    paths: SitePaths,
    input_path: Path,
    keep_original: bool,
    published_path: Path,
) -> str | None:
    if not input_path.exists():
        return None

    if input_path.resolve() == published_path.resolve():
        return None

    paths.inbox_processed.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archived_name = f"{stamp}-{input_path.name}"
    archived_path = paths.inbox_processed / archived_name

    if keep_original:
        shutil.copy2(input_path, archived_path)
        return to_display_path(archived_path, paths.root)

    # Move source out of its ad-hoc location into inbox/processed.
    shutil.move(str(input_path), str(archived_path))
    return to_display_path(archived_path, paths.root)


def article_metadata_from_file(paths: SitePaths, path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    fm, body = split_frontmatter(raw)

    fallback_title = extract_first_heading(body) or path.stem.replace("-", " ")
    parsed_date: date | None = None

    raw_date = fm.get("date")
    if isinstance(raw_date, str):
        try:
            parsed_date = parse_date_input(raw_date)
        except ValueError:
            parsed_date = None

    if parsed_date is None:
        # Infer from folder structure or fallback to filesystem mtime.
        parts = path.relative_to(paths.articles).parts
        if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
            try:
                parsed_date = date(int(parts[0]), int(parts[1]), 1)
            except ValueError:
                parsed_date = None

    if parsed_date is None:
        parsed_date = datetime.fromtimestamp(path.stat().st_mtime).date()

    tags = normalize_tags(fm.get("tags"))
    section = normalize_taxonomy_name(str(fm.get("section", "notes")), fallback="notes")
    topic = infer_topic(str(fm.get("topic", "")) if fm.get("topic") else None, tags, section)

    relative_no_ext = path.relative_to(paths.content).with_suffix("").as_posix()

    return {
        "title": str(fm.get("title") or fallback_title),
        "description": str(fm.get("description") or extract_description(body)),
        "date": parsed_date.strftime("%Y-%m-%d"),
        "tags": tags,
        "section": section,
        "topic": topic,
        "slug": str(fm.get("slug") or path.stem),
        "slugPath": relative_no_ext,
        "url": f"/{relative_no_ext}",
        "source": to_display_path(path, paths.root),
        "sourceFormat": str(fm.get("sourceFormat") or "markdown"),
        "featured": parse_bool(fm.get("featured"), default=False),
        "draft": parse_bool(fm.get("draft"), default=False),
    }


def issue_metadata_from_file(paths: SitePaths, path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    fm, body = split_frontmatter(raw)

    fallback_title = extract_first_heading(body) or path.stem.replace("-", " ")
    parsed_date: date | None = None
    raw_date = fm.get("date")
    if isinstance(raw_date, str):
        try:
            parsed_date = parse_date_input(raw_date)
        except ValueError:
            parsed_date = None

    if parsed_date is None:
        parsed_date = datetime.fromtimestamp(path.stat().st_mtime).date()

    articles = normalize_tags(fm.get("articles"))
    relative_no_ext = path.relative_to(paths.content).with_suffix("").as_posix()
    description = str(fm.get("description") or extract_description(body, min_len=80, max_len=180))
    tags = normalize_tags(fm.get("tags"))

    return {
        "title": str(fm.get("title") or fallback_title),
        "description": description,
        "date": parsed_date.strftime("%Y-%m-%d"),
        "slug": str(fm.get("slug") or path.stem),
        "slugPath": relative_no_ext,
        "url": f"/{relative_no_ext}",
        "source": to_display_path(path, paths.root),
        "featured": parse_bool(fm.get("featured"), default=False),
        "articles": articles,
        "count": len(articles),
        "tags": tags,
        "draft": parse_bool(fm.get("draft"), default=False),
    }


def sort_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def sort_key(item: dict[str, Any]) -> tuple[date, str]:
        try:
            d = parse_date_input(item.get("date"))
        except ValueError:
            d = date(1970, 1, 1)
        return (d, str(item.get("title", "")))

    return sorted(articles, key=sort_key, reverse=True)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pdf_filename(prefix: str, slug: str) -> str:
    safe_slug = re.sub(r"[^A-Za-z0-9._-]+", "-", slug).strip("-") or "edition"
    return f"{prefix}-{safe_slug}.pdf"


def register_pdf_fonts() -> str:
    font_name = "STSong-Light"
    try:
        pdfmetrics.getFont(font_name)
    except KeyError:
        pdfmetrics.registerFont(UnicodeCIDFont(font_name))
    return font_name


def make_pdf_styles() -> dict[str, ParagraphStyle]:
    styles = getSampleStyleSheet()
    font_name = register_pdf_fonts()
    return {
        "title": ParagraphStyle(
            "NewsTitle",
            parent=styles["Title"],
            fontName=font_name,
            fontSize=22,
            leading=26,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1d1a17"),
            spaceAfter=8,
        ),
        "deck": ParagraphStyle(
            "NewsDeck",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=11,
            leading=15,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#5e5245"),
            spaceAfter=12,
        ),
        "meta": ParagraphStyle(
            "NewsMeta",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#6b5d4e"),
            spaceAfter=6,
        ),
        "section": ParagraphStyle(
            "NewsSection",
            parent=styles["Heading2"],
            fontName=font_name,
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#7b261e"),
            spaceBefore=10,
            spaceAfter=6,
        ),
        "subsection": ParagraphStyle(
            "NewsSubsection",
            parent=styles["Heading3"],
            fontName=font_name,
            fontSize=11.5,
            leading=14,
            textColor=colors.HexColor("#2e2a26"),
            spaceBefore=6,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "NewsBody",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=10.3,
            leading=15.5,
            textColor=colors.HexColor("#241f1b"),
            spaceAfter=6,
        ),
        "bullet": ParagraphStyle(
            "NewsBullet",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=10,
            leading=14,
            leftIndent=8,
            bulletIndent=0,
            textColor=colors.HexColor("#241f1b"),
            spaceAfter=4,
        ),
        "note": ParagraphStyle(
            "NewsNote",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=9.2,
            leading=13,
            textColor=colors.HexColor("#4f5f68"),
            backColor=colors.HexColor("#f2ede4"),
            borderColor=colors.HexColor("#d8cab1"),
            borderWidth=0.5,
            borderPadding=8,
            spaceBefore=6,
            spaceAfter=8,
        ),
    }


def paragraph_text(text: str) -> str:
    escaped = html_escape(text.strip())
    return escaped.replace("\n", "<br/>")


def add_paragraph_block(story: list[Any], lines: list[str], style: ParagraphStyle) -> None:
    paragraphs = [chunk.strip() for chunk in "\n".join(lines).split("\n\n") if chunk.strip()]
    for paragraph in paragraphs:
        story.append(Paragraph(paragraph_text(paragraph), style))
        story.append(Spacer(1, 2 * mm))


def export_article_pdf(paths: SitePaths, article_path: Path, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    meta = meta or article_metadata_from_file(paths, article_path)
    layout = build_editorial_layout(article_path, meta)
    frontmatter, body = split_frontmatter(article_path.read_text(encoding="utf-8"))
    intro_text, blocks = parse_newspaper_blocks(body)
    pdf_path = paths.pdf_output / pdf_filename("article", meta["slug"])
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    styles = make_pdf_styles()
    story: list[Any] = []

    story.append(Paragraph(paragraph_text(meta["title"]), styles["title"]))
    story.append(Paragraph(paragraph_text(layout.get("deck") or meta.get("description", "")), styles["deck"]))
    story.append(
        Paragraph(
            paragraph_text(
                f"{meta['date']}  |  {title_case_taxonomy(meta['section'])}  |  {title_case_taxonomy(meta['topic'])}"
            ),
            styles["meta"],
        )
    )
    story.append(
        Paragraph(
            paragraph_text(
                f"Reading time {layout.get('readingTimeMinutes', 1)} min  |  Source format {frontmatter.get('sourceFormat', 'markdown')}"
            ),
            styles["meta"],
        )
    )

    takeaways = layout.get("takeaways") or []
    if takeaways:
        story.append(Paragraph("Quick Takeaways", styles["section"]))
        bullets = [
            ListItem(Paragraph(paragraph_text(item), styles["bullet"]))
            for item in takeaways[:4]
        ]
        story.append(ListFlowable(bullets, bulletType="bullet", start="circle"))
        story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("Editor Note", styles["section"]))
    story.append(Paragraph(paragraph_text(str(layout.get("editorNote") or meta["description"])), styles["note"]))

    if intro_text.strip():
        story.append(Paragraph("Lead Intro", styles["section"]))
        add_paragraph_block(story, intro_text.strip().splitlines(), styles["body"])

    if blocks:
        for block in blocks:
            block_title = str(block.get("title") or "Section").strip()
            story.append(Paragraph(paragraph_text(block_title), styles["section"]))
            add_paragraph_block(story, [line for line in block.get("lines", []) if str(line).strip()], styles["body"])
    else:
        story.append(Paragraph("Full Report", styles["section"]))
        add_paragraph_block(story, body.splitlines(), styles["body"])

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=meta["title"],
    )
    doc.build(story)
    return {
        "kind": "article",
        "path": to_display_path(pdf_path, paths.root),
        "source": to_display_path(article_path, paths.root),
    }


def export_issue_pdf(paths: SitePaths, issue_path: Path, issue_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    issue_meta = issue_meta or issue_metadata_from_file(paths, issue_path)
    frontmatter, body = split_frontmatter(issue_path.read_text(encoding="utf-8"))
    issue_articles = normalize_tags(frontmatter.get("articles"))
    pdf_path = paths.pdf_output / pdf_filename("issue", issue_meta["slug"])
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    styles = make_pdf_styles()
    story: list[Any] = []

    story.append(Paragraph(paragraph_text(issue_meta["title"]), styles["title"]))
    story.append(Paragraph(paragraph_text(issue_meta["description"]), styles["deck"]))
    story.append(
        Paragraph(
            paragraph_text(f"{issue_meta['date']}  |  {issue_meta['count']} story slots"),
            styles["meta"],
        )
    )

    if issue_articles:
        story.append(Paragraph("Edition Contents", styles["section"]))
        items: list[ListItem] = []
        for slug_path in issue_articles:
            article_path = paths.content / f"{slug_path}.md"
            if not article_path.exists():
                continue
            article_meta = article_metadata_from_file(paths, article_path)
            line = f"{article_meta['title']} - {article_meta['description']}"
            items.append(ListItem(Paragraph(paragraph_text(line), styles["bullet"])))
        if items:
            story.append(ListFlowable(items, bulletType="1"))
            story.append(Spacer(1, 3 * mm))

    add_paragraph_block(story, body.splitlines(), styles["body"])

    for slug_path in issue_articles:
        article_path = paths.content / f"{slug_path}.md"
        if not article_path.exists():
            continue
        article_meta = article_metadata_from_file(paths, article_path)
        layout = build_editorial_layout(article_path, article_meta)
        story.append(PageBreak())
        story.append(Paragraph(paragraph_text(article_meta["title"]), styles["title"]))
        story.append(Paragraph(paragraph_text(layout.get("deck") or article_meta["description"]), styles["deck"]))
        story.append(Paragraph(paragraph_text(f"{article_meta['date']}  |  {title_case_taxonomy(article_meta['section'])}"), styles["meta"]))
        story.append(Paragraph(paragraph_text(str(layout.get("editorNote") or article_meta["description"])), styles["note"]))
        brief_intro = layout.get("intro") or article_meta["description"]
        story.append(Paragraph("Story Brief", styles["section"]))
        story.append(Paragraph(paragraph_text(str(brief_intro)), styles["body"]))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=issue_meta["title"],
    )
    doc.build(story)
    return {
        "kind": "issue",
        "path": to_display_path(pdf_path, paths.root),
        "source": to_display_path(issue_path, paths.root),
    }


def rebase_relative_url(reference: str, source_dir: Path, target_dir: Path) -> str:
    parts = urlsplit(reference)
    if (
        parts.scheme
        or parts.netloc
        or reference.startswith("/")
        or reference.startswith("#")
        or not parts.path
    ):
        return reference

    target_path = (source_dir / parts.path).resolve()
    rebased_path = os.path.relpath(target_path, target_dir.resolve()).replace(os.sep, "/")
    if parts.path.endswith("/") and not rebased_path.endswith("/"):
        rebased_path = f"{rebased_path}/"

    return urlunsplit(("", "", rebased_path, parts.query, parts.fragment))


def rewrite_alias_html(html_text: str, source_html: Path, alias_html: Path) -> str:
    source_dir = source_html.parent
    target_dir = alias_html.parent

    def replace_attr(match: re.Match[str]) -> str:
        url = match.group("url")
        rebased = rebase_relative_url(url, source_dir, target_dir)
        return f'{match.group("attr")}{match.group("quote")}{rebased}{match.group("quote")}'

    def replace_fetch(match: re.Match[str]) -> str:
        url = match.group("url")
        rebased = rebase_relative_url(url, source_dir, target_dir)
        return f'{match.group("prefix")}{match.group("quote")}{rebased}{match.group("quote")}'

    html_text = re.sub(
        r'(?P<attr>\b(?:href|src)=)(?P<quote>["\'])(?P<url>[^"\']+)(?P=quote)',
        replace_attr,
        html_text,
    )
    html_text = re.sub(
        r'(?P<prefix>\bfetch\()(?P<quote>["\'])(?P<url>[^"\']+)(?P=quote)',
        replace_fetch,
        html_text,
    )
    return html_text


def create_file_protocol_aliases(site_root: Path) -> None:
    public_root = site_root / "public"
    if not public_root.exists():
        return

    for html_path in public_root.rglob("*.html"):
        if html_path.name == "index.html":
            continue

        alias_dir = html_path.with_suffix("")
        alias_dir.mkdir(parents=True, exist_ok=True)
        alias_html = alias_dir / "index.html"
        alias_html.write_text(
            rewrite_alias_html(html_path.read_text(encoding="utf-8"), html_path, alias_html),
            encoding="utf-8",
        )


def resolve_file_protocol_href(reference: str, html_path: Path) -> str:
    parts = urlsplit(reference)
    if (
        parts.scheme
        or parts.netloc
        or reference.startswith("/")
        or reference.startswith("#")
        or not parts.path
    ):
        return reference

    source_dir = html_path.parent.resolve()
    candidate = (source_dir / parts.path).resolve()
    target_path: Path | None = None

    if not Path(parts.path).suffix:
        html_candidate = candidate.with_suffix(".html")
        index_candidate = candidate / "index.html"
        if html_candidate.exists():
            target_path = html_candidate
        elif index_candidate.exists():
            target_path = index_candidate
    elif candidate.exists():
        target_path = candidate

    if target_path is None:
        return reference

    relative_target = os.path.relpath(target_path, source_dir).replace(os.sep, "/")
    if relative_target == ".":
        relative_target = "index.html"

    return urlunsplit(("", "", relative_target, parts.query, parts.fragment))


def rewrite_file_protocol_links(site_root: Path) -> None:
    public_root = site_root / "public"
    if not public_root.exists():
        return

    def replace_href(match: re.Match[str], html_path: Path) -> str:
        url = match.group("url")
        rewritten = resolve_file_protocol_href(url, html_path)
        return f'{match.group("attr")}{match.group("quote")}{rewritten}{match.group("quote")}'

    for html_path in public_root.rglob("*.html"):
        original = html_path.read_text(encoding="utf-8")
        rewritten = re.sub(
            r'(?P<attr>\bhref=)(?P<quote>["\'])(?P<url>[^"\']+)(?P=quote)',
            lambda match: replace_href(match, html_path),
            original,
        )
        if rewritten != original:
            html_path.write_text(rewritten, encoding="utf-8")


def rebuild_indexes(site_root: Path | None = None, limit: int = 12) -> dict[str, Any]:
    paths = make_site_paths(site_root or ENGINE_ROOT)
    ensure_site_skeleton(paths)
    layouts_root = paths.generated / "layouts"
    shutil.rmtree(layouts_root, ignore_errors=True)

    articles: list[dict[str, Any]] = []
    for article_path in paths.articles.rglob("*.md"):
        try:
            meta = article_metadata_from_file(paths, article_path)
            if not meta.get("draft", False):
                articles.append(meta)
                layout = build_editorial_layout(article_path, meta)
                write_json(
                    layouts_root / Path(meta["slugPath"]).with_suffix(".json"),
                    layout,
                )
        except Exception:
            # Never allow one malformed file to break global index generation.
            continue

    issue_items: list[dict[str, Any]] = []
    for issue_path in paths.issues.rglob("*.md"):
        if issue_path.name == "index.md":
            continue
        try:
            meta = issue_metadata_from_file(paths, issue_path)
            if not meta.get("draft", False):
                issue_items.append(meta)
        except Exception:
            continue

    articles = sort_articles(articles)
    issue_items = sort_articles(issue_items)
    generated_at = datetime.now().isoformat(timespec="seconds")

    latest_items = articles[:limit]
    write_json(
        paths.generated / "latest.json",
        {"generatedAt": generated_at, "items": latest_items},
    )

    archives_map: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for article in articles:
        y, m, _ = article["date"].split("-")
        archives_map.setdefault((y, m), []).append(article)

    archive_entries = []
    for (year, month), items in sorted(archives_map.items(), reverse=True):
        archive_entries.append(
            {
                "year": year,
                "month": month,
                "count": len(items),
                "articles": items,
            }
        )

    years: dict[str, list[dict[str, Any]]] = {}
    for entry in archive_entries:
        years.setdefault(entry["year"], []).append(
            {"month": entry["month"], "count": entry["count"]}
        )

    year_rows = [
        {"year": year, "months": months}
        for year, months in sorted(years.items(), reverse=True)
    ]

    write_json(
        paths.generated / "archives.json",
        {
            "generatedAt": generated_at,
            "entries": archive_entries,
            "years": year_rows,
        },
    )

    tags_map: dict[str, list[dict[str, Any]]] = {}
    for article in articles:
        for tag in article.get("tags", []):
            tags_map.setdefault(tag, []).append(article)

    tags_rows = [
        {
            "tag": tag,
            "count": len(items),
            "articles": items,
        }
        for tag, items in sorted(tags_map.items(), key=lambda x: (len(x[1]), x[0]), reverse=True)
    ]

    write_json(
        paths.generated / "tags.json",
        {
            "generatedAt": generated_at,
            "tags": tags_rows,
        },
    )

    sections_map: dict[str, list[dict[str, Any]]] = {}
    for article in articles:
        section = normalize_taxonomy_name(article.get("section", "notes"), fallback="notes")
        sections_map.setdefault(section, []).append(article)

    sections_rows = [
        {
            "section": section,
            "count": len(items),
            "articles": items,
        }
        for section, items in sorted(
            sections_map.items(), key=lambda x: (len(x[1]), x[0]), reverse=True
        )
    ]

    write_json(
        paths.generated / "sections.json",
        {
            "generatedAt": generated_at,
            "sections": sections_rows,
        },
    )

    topic_map: dict[str, list[dict[str, Any]]] = {}
    for article in articles:
        topic = normalize_taxonomy_name(article.get("topic", article.get("section", "notes")), fallback="notes")
        topic_map.setdefault(topic, []).append(article)

    for section_name in sorted(set(DEFAULT_SECTIONS) | set(sections_map)):
        sync_section_collection_page(paths, section_name, sections_map.get(section_name, []))

    for topic_name in sorted(set(DEFAULT_TOPICS) | set(topic_map)):
        sync_topic_collection_page(paths, topic_name, topic_map.get(topic_name, []))

    featured_items = [article for article in articles if article.get("featured")]
    write_json(
        paths.generated / "featured.json",
        {
            "generatedAt": generated_at,
            "items": featured_items,
        },
    )

    write_json(
        paths.generated / "issues.json",
        {
            "generatedAt": generated_at,
            "items": issue_items,
        },
    )

    sync_issue_collection_page(paths, issue_items)

    return {
        "generatedAt": generated_at,
        "articleCount": len(articles),
        "issueCount": len(issue_items),
        "latestCount": len(latest_items),
        "featuredCount": len(featured_items),
        "sections": len(sections_rows),
        "tags": len(tags_rows),
    }


def run_quartz_build(site_root: Path | None = None) -> dict[str, Any]:
    site_root = (site_root or ENGINE_ROOT).resolve()
    cmd = [
        "node",
        str(ENGINE_ROOT / "quartz" / "bootstrap-cli.mjs"),
        "build",
        "--directory",
        str(site_root / "content"),
        "--output",
        str(site_root / "public"),
    ]
    env = os.environ.copy()
    env.setdefault("NPM_CONFIG_CACHE", str(ENGINE_ROOT / ".npm-cache"))
    env["QUARTZ_SITE_ROOT"] = str(site_root)
    process = subprocess.run(
        cmd,
        cwd=ENGINE_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    if process.returncode == 0:
        create_file_protocol_aliases(site_root)
        rewrite_file_protocol_links(site_root)

    return {
        "command": " ".join(cmd),
        "success": process.returncode == 0,
        "returnCode": process.returncode,
        "stdoutTail": process.stdout[-4000:],
        "stderrTail": process.stderr[-4000:],
    }


def publish_article(
    request: PublishRequest,
    run_build: bool = True,
    run_rebuild: bool = True,
) -> dict[str, Any]:
    site_root = request.site_root or default_site_root_for_input(request.input_path)
    paths = make_site_paths(site_root)
    ensure_site_skeleton(paths)

    frontmatter, body = split_frontmatter(request.markdown_text)
    source_title = request.title or frontmatter.get("title") or extract_first_heading(body)
    if not source_title:
        source_title = f"Article {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    if request.publish_date:
        publish_day = parse_date_input(request.publish_date)
    else:
        fm_date = frontmatter.get("date")
        if isinstance(fm_date, str) and fm_date.strip():
            try:
                publish_day = parse_date_input(fm_date)
            except ValueError:
                publish_day = datetime.now().date()
        else:
            publish_day = datetime.now().date()
    date_str = publish_day.strftime("%Y-%m-%d")

    raw_tags = request.tags if request.tags is not None else frontmatter.get("tags")
    tags = normalize_tags(raw_tags)

    section = normalize_taxonomy_name(
        request.section if request.section is not None else frontmatter.get("section"),
        fallback="notes",
    )

    topic = infer_topic(request.topic or frontmatter.get("topic"), tags, section)

    ensure_section_page(paths, section)
    ensure_topic_page(paths, topic)

    description = str(frontmatter.get("description") or extract_description(body))

    desired_slug = ""
    fm_slug = frontmatter.get("slug")
    if isinstance(fm_slug, str):
        desired_slug = sanitize_slug(fm_slug)

    if not desired_slug:
        desired_slug = f"{date_str}-{slug_fragment(source_title)}"

    year_dir = str(publish_day.year)
    month_dir = f"{publish_day.month:02d}"
    target_dir = paths.articles / year_dir / month_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    final_slug, collision = resolve_unique_slug(target_dir, desired_slug)
    output_path = target_dir / f"{final_slug}.md"

    is_featured = request.featured or parse_bool(frontmatter.get("featured"), default=False)
    is_draft = parse_bool(frontmatter.get("draft"), default=False)

    canonical_frontmatter = {
        "title": str(source_title),
        "description": description,
        "date": date_str,
        "tags": tags,
        "section": section,
        "topic": topic,
        "slug": final_slug,
        "sourceFormat": request.source_format or "markdown",
        "featured": is_featured,
        "draft": is_draft,
    }

    cleaned_body = body.strip() + "\n"
    content = f"{render_frontmatter(canonical_frontmatter)}\n\n{cleaned_body}"
    output_path.write_text(content, encoding="utf-8")

    archived_original = None
    if request.input_path is not None:
        archived_original = archive_original_input(
            paths,
            request.input_path,
            keep_original=request.keep_original,
            published_path=output_path,
        )

    pdf_result = export_article_pdf(paths, output_path) if request.export_pdf else None

    indexes_result = (
        rebuild_indexes(site_root=paths.root)
        if run_rebuild
        else {"skipped": True}
    )
    build_result = (
        run_quartz_build(site_root=paths.root)
        if run_build
        else {"success": True, "skipped": True}
    )

    return {
        "ok": build_result.get("success", False),
        "input": str(request.input_path) if request.input_path else "<inline-text>",
        "siteRoot": str(paths.root),
        "output": to_display_path(output_path, paths.root),
        "slug": final_slug,
        "url": f"/articles/{year_dir}/{month_dir}/{final_slug}",
        "section": section,
        "topic": topic,
        "tags": tags,
        "collisionResolved": collision,
        "archivedOriginal": archived_original,
        "generated": indexes_result,
        "pdf": pdf_result,
        "build": build_result,
        "sourceFormat": request.source_format or "markdown",
    }


def publish_issue(
    *,
    requests: list[PublishRequest],
    title: str | None = None,
    publish_date: str | None = None,
    featured: bool = False,
    site_root: Path | None = None,
    export_pdf: bool = False,
) -> dict[str, Any]:
    if not requests:
        raise ValueError("At least one input is required to publish an issue.")

    effective_site_root = site_root or requests[0].site_root or default_site_root_for_input(requests[0].input_path)
    paths = make_site_paths(effective_site_root)
    ensure_site_skeleton(paths)

    article_results: list[dict[str, Any]] = []
    article_metas: list[dict[str, Any]] = []
    archived_originals: list[str] = []

    for request in requests:
        request.site_root = effective_site_root
        result = publish_article(request=request, run_build=False, run_rebuild=False)
        article_results.append(result)
        article_path = paths.content / f"{result['output'].removeprefix('content/')}"
        article_metas.append(article_metadata_from_file(paths, article_path))
        if result.get("archivedOriginal"):
            archived_originals.append(str(result["archivedOriginal"]))

    article_metas = sort_articles(article_metas)
    issue_day = parse_date_input(publish_date) if publish_date else parse_date_input(article_metas[0]["date"])
    date_str = issue_day.strftime("%Y-%m-%d")

    dominant_section = article_metas[0]["section"] if article_metas else "notes"
    merged_tags: list[str] = []
    seen_tags: set[str] = set()
    for meta in article_metas:
        for tag in meta.get("tags", []):
            if tag in seen_tags:
                continue
            merged_tags.append(tag)
            seen_tags.add(tag)
    if not merged_tags:
        merged_tags.append(dominant_section)

    topic = article_metas[0]["topic"] if article_metas else dominant_section
    issue_title = title or f"{date_str} edition"
    issue_description = extract_description(
        " ".join(meta["description"] for meta in article_metas),
        min_len=80,
        max_len=180,
    )

    issue_slug = f"{date_str}-{slug_fragment(issue_title)}"
    year_dir = str(issue_day.year)
    month_dir = f"{issue_day.month:02d}"
    target_dir = paths.issues / year_dir / month_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    final_slug, collision = resolve_unique_slug(target_dir, issue_slug)
    issue_path = target_dir / f"{final_slug}.md"

    lead = article_metas[0] if article_metas else None
    feature_articles = article_metas[1:3]
    brief_articles = article_metas[3:]
    issue_body_lines = [
        f"## Lead Story",
        "",
    ]
    if lead:
        issue_body_lines.extend(
            [
                f"### [{lead['title']}](../../../{lead['slugPath']})",
                "",
                lead["description"],
                "",
            ]
        )

    if feature_articles:
        issue_body_lines.extend(["## Feature Desk", ""])
        for item in feature_articles:
            issue_body_lines.extend(
                [
                    f"- [{item['title']}](../../../{item['slugPath']}) - {item['description']}",
                ]
            )
        issue_body_lines.append("")

    if brief_articles:
        issue_body_lines.extend(["## Brief Wire", ""])
        for item in brief_articles:
            issue_body_lines.extend(
                [
                    f"- [{item['title']}](../../../{item['slugPath']})",
                ]
            )
        issue_body_lines.append("")

    issue_body_lines.extend(
        [
            "## Editorial Notes",
            "",
            f"- This edition gathers {len(article_metas)} published story draft(s) into one navigable issue.",
            f"- Lead priority falls on **{lead['title']}**." if lead else "- Lead priority will appear after the first article is published.",
            f"- Shared topic focus: **{title_case_taxonomy(topic)}**.",
            "",
            "## Contents",
            "",
        ]
    )
    for index, meta in enumerate(article_metas, start=1):
        issue_body_lines.append(f"{index}. [{meta['title']}](../../../{meta['slugPath']})")

    issue_frontmatter = {
        "title": issue_title,
        "description": issue_description,
        "date": date_str,
        "tags": merged_tags,
        "slug": final_slug,
        "featured": featured,
        "draft": False,
        "articles": [meta["slugPath"] for meta in article_metas],
    }
    issue_body = "\n".join(issue_body_lines).strip() + "\n"
    issue_path.write_text(
        f"{render_issue_frontmatter(issue_frontmatter)}\n\n{issue_body}",
        encoding="utf-8",
    )

    indexes_result = rebuild_indexes(site_root=paths.root)
    build_result = run_quartz_build(site_root=paths.root)
    pdf_result = export_issue_pdf(paths, issue_path) if export_pdf else None

    return {
        "ok": build_result.get("success", False),
        "siteRoot": str(paths.root),
        "issue": {
            "title": issue_title,
            "output": to_display_path(issue_path, paths.root),
            "slug": final_slug,
            "url": f"/issues/{year_dir}/{month_dir}/{final_slug}",
            "collisionResolved": collision,
        },
        "articles": article_results,
        "archivedOriginals": archived_originals,
        "generated": indexes_result,
        "pdf": pdf_result,
        "build": build_result,
        "tags": merged_tags,
        "topic": topic,
        "section": dominant_section,
    }


def add_common_arguments(parser: argparse.ArgumentParser, include_input: bool = True) -> None:
    if include_input:
        parser.add_argument("--input", required=True, help="Path to markdown file")

    parser.add_argument("--section", default="notes", help="Section name, e.g. learning")
    parser.add_argument("--tags", default="", help="Comma-separated tags")
    parser.add_argument("--title", default=None, help="Override title")
    parser.add_argument("--date", default=None, help="Publish date in YYYY-MM-DD")
    parser.add_argument("--featured", action="store_true", help="Mark as featured article")
    parser.add_argument("--topic", default=None, help="Topic name override")
    parser.add_argument("--export-pdf", action="store_true", help="Also export a printable PDF")
    parser.add_argument(
        "--site-root",
        default=None,
        help="Target site root. If omitted for external files, output defaults to <source-project>/newspaper",
    )


__all__ = [
    "PublishRequest",
    "ENGINE_ROOT",
    "ensure_site_skeleton",
    "make_site_paths",
    "normalize_tags",
    "parse_bool",
    "publish_article",
    "publish_issue",
    "rebuild_indexes",
    "add_common_arguments",
    "split_frontmatter",
    "article_metadata_from_file",
    "issue_metadata_from_file",
    "export_article_pdf",
    "export_issue_pdf",
]
