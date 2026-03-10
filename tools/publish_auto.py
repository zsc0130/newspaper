#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from publish_lib import ENGINE_ROOT, PublishRequest, parse_bool, publish_article, split_frontmatter


SECTION_KEYWORDS = {
    "research": [
        "research",
        "paper",
        "arxiv",
        "experiment",
        "benchmark",
        "hypothesis",
        "study",
        "论文",
        "实验",
        "研究",
        "假设",
        "benchmark",
    ],
    "coding": [
        "code",
        "coding",
        "bug",
        "debug",
        "refactor",
        "implementation",
        "api",
        "deploy",
        "python",
        "typescript",
        "工程",
        "代码",
        "实现",
        "调试",
    ],
    "learning": [
        "learn",
        "learning",
        "tutorial",
        "course",
        "lesson",
        "concept",
        "note",
        "summary",
        "学习",
        "教程",
        "笔记",
        "课程",
        "总结",
    ],
}

TAG_KEYWORDS = {
    "rl": ["reinforcement learning", "policy gradient", "ppo", "dqn", "agent", "rl", "强化学习", "策略梯度"],
    "llm": ["llm", "language model", "gpt", "transformer", "prompt", "rag", "大模型", "语言模型"],
    "engineering": ["system", "infra", "engineering", "architecture", "pipeline", "deploy", "工程", "架构"],
    "agents": ["agent", "workflow", "tool use", "automation", "代理", "工作流"],
    "python": ["python", "pyproject", "pandas", "numpy"],
    "typescript": ["typescript", "ts", "react", "node", "npm"],
    "research": ["paper", "experiment", "survey", "ablation", "论文", "实验", "调研"],
}


def tokenize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def infer_section(title: str, body: str) -> str:
    text = tokenize(f"{title} {body}")
    scores = {section: 0 for section in SECTION_KEYWORDS}
    for section, keywords in SECTION_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text:
                scores[section] += 1

    best_section, best_score = max(scores.items(), key=lambda item: item[1])
    return best_section if best_score > 0 else "notes"


def infer_tags(title: str, body: str, section: str) -> list[str]:
    text = tokenize(f"{title} {body}")
    scored: list[tuple[int, str]] = []
    for tag, keywords in TAG_KEYWORDS.items():
        score = sum(1 for keyword in keywords if keyword in text)
        if score > 0:
            scored.append((score, tag))

    scored.sort(key=lambda item: (-item[0], item[1]))
    tags = [tag for _score, tag in scored[:3]]
    if not tags and section != "notes":
        tags.append(section)
    return tags


def infer_topic(tags: list[str], section: str) -> str:
    if tags:
        return tags[0]
    return section


def optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publish a markdown file with auto-inferred section/tags/topic into a per-project newspaper site."
    )
    parser.add_argument("input", help="Markdown file path to publish")
    parser.add_argument(
        "--move-original",
        action="store_true",
        help="Move the original file into the target newspaper archive instead of keeping it in place.",
    )
    parser.add_argument("--site-root", default=None, help="Optional explicit newspaper site root")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = (ENGINE_ROOT / input_path).resolve()

    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (ENGINE_ROOT / site_root).resolve()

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
        frontmatter, body = split_frontmatter(markdown_text)
        title = str(frontmatter.get("title") or input_path.stem)
        heading_match = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
        if heading_match:
            title = heading_match.group(1).strip()

        section = str(frontmatter.get("section") or infer_section(title, body))
        tags_value = frontmatter.get("tags")
        if isinstance(tags_value, list):
            tags = ",".join(str(tag) for tag in tags_value)
        elif isinstance(tags_value, str) and tags_value.strip():
            tags = tags_value
        else:
            tags = ",".join(infer_tags(title, body, section))
        topic = str(frontmatter.get("topic") or infer_topic([tag for tag in tags.split(",") if tag], section))

        request = PublishRequest(
            markdown_text=markdown_text,
            input_path=input_path,
            title=optional_text(frontmatter.get("title")),
            section=section,
            tags=tags,
            publish_date=optional_text(frontmatter.get("date")),
            featured=parse_bool(frontmatter.get("featured", False)),
            topic=topic,
            keep_original=not args.move_original,
            site_root=site_root,
        )
        result = publish_article(request=request, run_build=True)
        result["autoInferred"] = {
            "section": section,
            "tags": [tag for tag in tags.split(",") if tag],
            "topic": topic,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
