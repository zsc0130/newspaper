#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
from urllib.parse import urlsplit, urlunsplit
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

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


@dataclass(frozen=True)
class SitePaths:
    root: Path
    content: Path
    articles: Path
    sections: Path
    topics: Path
    generated: Path
    inbox_processed: Path
    output: Path


def make_site_paths(root: Path) -> SitePaths:
    root = root.resolve()
    content = root / "content"
    return SitePaths(
        root=root,
        content=content,
        articles=content / "articles",
        sections=content / "sections",
        topics=content / "topics",
        generated=content / "_generated",
        inbox_processed=root / "inbox" / "processed",
        output=root / "public",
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
    paths.sections.mkdir(parents=True, exist_ok=True)
    paths.topics.mkdir(parents=True, exist_ok=True)
    paths.generated.mkdir(parents=True, exist_ok=True)
    paths.inbox_processed.mkdir(parents=True, exist_ok=True)

    ensure_index_page(paths)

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
        "intro": extract_description(intro_text or body, min_len=80, max_len=220),
        "source": meta["source"],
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
        "featured": parse_bool(fm.get("featured"), default=False),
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

    articles = sort_articles(articles)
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

    return {
        "generatedAt": generated_at,
        "articleCount": len(articles),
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


def publish_article(request: PublishRequest, run_build: bool = True) -> dict[str, Any]:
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

    indexes_result = rebuild_indexes(site_root=paths.root)
    build_result = (
        run_quartz_build(site_root=paths.root) if run_build else {"success": True, "skipped": True}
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
        "build": build_result,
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
    parser.add_argument(
        "--site-root",
        default=None,
        help="Target site root. If omitted for external files, output defaults to <source-project>/newspaper",
    )


__all__ = [
    "PublishRequest",
    "ENGINE_ROOT",
    "ensure_site_skeleton",
    "publish_article",
    "rebuild_indexes",
    "add_common_arguments",
]
