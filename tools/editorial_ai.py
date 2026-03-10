#!/usr/bin/env python3
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

SECTION_KEYWORDS = {
    "research": [
        "research",
        "paper",
        "arxiv",
        "experiment",
        "benchmark",
        "hypothesis",
        "study",
        "proof",
        "论文",
        "实验",
        "研究",
        "假设",
        "证明",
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
    "typescript": ["typescript", "react", "node", "npm"],
    "research": ["paper", "experiment", "survey", "ablation", "proof", "论文", "实验", "调研", "证明"],
    "latex": ["latex", "tex", "equation", "公式", "定理", "lemma"],
}

INLINE_COMMANDS = [
    (r"\\textbf\{([^{}]*)\}", r"**\\1**"),
    (r"\\textit\{([^{}]*)\}", r"*\\1*"),
    (r"\\emph\{([^{}]*)\}", r"*\\1*"),
    (r"\\underline\{([^{}]*)\}", r"_\\1_"),
    (r"\\texttt\{([^{}]*)\}", r"`\\1`"),
    (r"\\href\{([^{}]*)\}\{([^{}]*)\}", r"[\\2](\\1)"),
    (r"\\url\{([^{}]*)\}", r"<\\1>"),
]

LIST_BLOCK_PATTERN = re.compile(r"\\begin\{(?P<kind>itemize|enumerate)\}(?P<body>[\s\S]*?)\\end\{(?P=kind)\}")
EQUATION_BLOCK_PATTERN = re.compile(r"\\begin\{(?P<kind>equation\*?|align\*?|gather\*?)\}(?P<body>[\s\S]*?)\\end\{(?P=kind)\}")
FILE_TOKEN_PATTERN = re.compile(r"(?:~?/[^\s,，；;\)\]\}]+\.(?:md|markdown|tex|latex|txt))|(?:\.?\.?/[^\s,，；;\)\]\}]+\.(?:md|markdown|tex|latex|txt))|(?:[A-Za-z0-9_./-]+\.(?:md|markdown|tex|latex|txt))")


def tokenize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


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
    tags = [tag for _score, tag in scored[:4]]
    if not tags and section != "notes":
        tags.append(section)
    return tags


def infer_topic(tags: list[str], section: str) -> str:
    if tags:
        return tags[0]
    return section


def normalize_spacing(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def strip_latex_comments(text: str) -> str:
    lines: list[str] = []
    for raw_line in text.replace("\r\n", "\n").split("\n"):
        line = re.sub(r"(?<!\\)%.*$", "", raw_line)
        lines.append(line)
    return "\n".join(lines)


def unwrap_latex_braces(text: str) -> str:
    for _ in range(4):
        text = re.sub(r"\\(?:texorpdfstring|mbox)\{([^{}]*)\}(?:\{[^{}]*\})?", r"\1", text)
        text = re.sub(r"\{([^{}]*)\}", lambda m: m.group(1) if "\\" not in m.group(1) else m.group(0), text)
    return text


def convert_latex_lists(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        kind = match.group("kind")
        body = match.group("body")
        items = re.findall(r"\\item\s*([\s\S]*?)(?=(?:\\item|$))", body)
        lines: list[str] = []
        for index, item in enumerate(items, start=1):
            cleaned = item.strip()
            cleaned = re.sub(r"\s+", " ", cleaned)
            prefix = f"{index}. " if kind == "enumerate" else "- "
            if cleaned:
                lines.append(f"{prefix}{cleaned}")
        return "\n" + "\n".join(lines) + "\n"

    return LIST_BLOCK_PATTERN.sub(repl, text)


def convert_latex_equations(text: str) -> str:
    text = re.sub(r"\\\[(.*?)\\\]", lambda m: f"\n$$\n{m.group(1).strip()}\n$$\n", text, flags=re.DOTALL)
    text = re.sub(r"\\\((.*?)\\\)", lambda m: f"${m.group(1).strip()}$", text, flags=re.DOTALL)

    def repl(match: re.Match[str]) -> str:
        return f"\n$$\n{match.group('body').strip()}\n$$\n"

    return EQUATION_BLOCK_PATTERN.sub(repl, text)


def convert_latex_sections(text: str) -> str:
    mappings = [
        (r"\\section\*?\{([^{}]+)\}", r"\n## \1\n"),
        (r"\\subsection\*?\{([^{}]+)\}", r"\n### \1\n"),
        (r"\\subsubsection\*?\{([^{}]+)\}", r"\n#### \1\n"),
        (r"\\paragraph\*?\{([^{}]+)\}", r"\n**\1**\n"),
    ]
    for pattern, replacement in mappings:
        text = re.sub(pattern, replacement, text)
    return text


def convert_inline_latex_commands(text: str) -> str:
    for pattern, replacement in INLINE_COMMANDS:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r"\\cite\{([^{}]+)\}", r"[cite: \1]", text)
    text = re.sub(r"\\ref\{([^{}]+)\}", r"\1", text)
    text = re.sub(r"\\label\{[^{}]+\}", "", text)
    return text


def cleanup_latex_commands(text: str) -> str:
    text = re.sub(r"\\begin\{document\}", "", text)
    text = re.sub(r"\\end\{document\}", "", text)
    text = re.sub(r"\\maketitle", "", text)
    text = re.sub(r"\\tableofcontents", "", text)
    text = re.sub(r"\\newpage", "\n\n", text)
    text = re.sub(r"\\clearpage", "\n\n", text)
    text = re.sub(r"\\(?:documentclass|usepackage|geometry|setlength|bibliographystyle|bibliography)(?:\[[^\]]*\])?\{[^{}]*\}", "", text)
    text = re.sub(r"\\(?:author|date|thanks)\{[^{}]*\}", "", text)
    text = re.sub(r"\\(?:begin|end)\{[^{}]+\}", "", text)
    text = re.sub(r"\\[A-Za-z@]+(?:\[[^\]]*\])?", "", text)
    text = text.replace("~", " ")
    return text


def latex_to_markdown(latex_text: str, fallback_title: str | None = None) -> tuple[str, dict[str, Any]]:
    source = strip_latex_comments(latex_text)
    title_match = re.search(r"\\title\{([^{}]+)\}", source)
    title = title_match.group(1).strip() if title_match else (fallback_title or "Untitled Latex Article")

    body_match = re.search(r"\\begin\{document\}(?P<body>[\s\S]*?)\\end\{document\}", source)
    body = body_match.group("body") if body_match else source
    body = convert_latex_lists(body)
    body = convert_latex_equations(body)
    body = convert_latex_sections(body)
    body = convert_inline_latex_commands(body)
    body = cleanup_latex_commands(body)
    body = unwrap_latex_braces(body)
    body = re.sub(r"[ \t]+", " ", body)
    body = normalize_spacing(body)

    if not body.strip().startswith("# "):
        body = f"# {title}\n\n{body}"

    return body, {
        "format": "latex",
        "title": title,
    }


def load_source_as_markdown(input_path: Path, title_override: str | None = None) -> tuple[str, dict[str, Any]]:
    raw = input_path.read_text(encoding="utf-8")
    suffix = input_path.suffix.lower()
    if suffix in {".tex", ".latex"}:
        markdown, meta = latex_to_markdown(raw, fallback_title=title_override or input_path.stem)
        meta["sourcePath"] = str(input_path)
        return markdown, meta

    title = title_override or input_path.stem
    return raw, {"format": "markdown", "title": title, "sourcePath": str(input_path)}


def extract_input_paths(instruction: str, cwd: Path | None = None) -> list[Path]:
    base = (cwd or Path.cwd()).resolve()
    seen: set[Path] = set()
    paths: list[Path] = []
    for token in FILE_TOKEN_PATTERN.findall(instruction):
        candidate = Path(token.strip('"\''))
        if not candidate.is_absolute():
            candidate = (base / candidate).resolve()
        else:
            candidate = candidate.expanduser().resolve()
        if candidate in seen:
            continue
        seen.add(candidate)
        paths.append(candidate)
    return paths


def _capture_after_keyword(patterns: list[str], instruction: str) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, instruction, flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip().strip("。.;；，,")
            if value:
                return value
    return None


def parse_tag_string(tag_text: str | None) -> list[str]:
    if not tag_text:
        return []
    raw = re.split(r"[,，/|]\s*|\s+", tag_text.strip())
    return [item.strip() for item in raw if item.strip()]


def slugify_hint(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower().strip()
    ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text)
    ascii_text = re.sub(r"-+", "-", ascii_text).strip("-")
    return ascii_text


def parse_natural_publish_request(instruction: str, cwd: Path | None = None) -> dict[str, Any]:
    instruction = instruction.strip()
    paths = extract_input_paths(instruction, cwd=cwd)
    tags = parse_tag_string(
        _capture_after_keyword(
            [
                r"(?:标签|tags?)\s*[:：]\s*([^\n]+)",
                r"(?:标签|tags?)\s+([A-Za-z0-9_\-/，,\u4e00-\u9fff ]+)",
            ],
            instruction,
        )
    )
    section = _capture_after_keyword(
        [r"(?:栏目|section)\s*[:：]\s*([A-Za-z0-9_\-/\u4e00-\u9fff]+)", r"(?:栏目|section)\s+([A-Za-z0-9_\-/\u4e00-\u9fff]+)"],
        instruction,
    )
    topic = _capture_after_keyword(
        [r"(?:专题|topic)\s*[:：]\s*([A-Za-z0-9_\-/\u4e00-\u9fff]+)", r"(?:专题|topic)\s+([A-Za-z0-9_\-/\u4e00-\u9fff]+)"],
        instruction,
    )
    title = _capture_after_keyword(
        [r"(?:标题|title)\s*[:：]\s*([^\n]+)", r"命名为\s*[\"']?([^\"'\n]+)[\"']?"],
        instruction,
    )
    date_text = "today" if "今天" in instruction or "today" in instruction.lower() else None
    wants_issue = len(paths) > 1 or any(keyword in instruction.lower() for keyword in ["合刊", "一期", "issue", "edition"])
    wants_pdf = any(keyword in instruction.lower() for keyword in ["pdf", "导出pdf", "生成pdf", "打印版"])
    featured = any(keyword in instruction.lower() for keyword in ["头条", "featured", "重点"])
    keep_original = not any(keyword in instruction.lower() for keyword in ["移动原文", "move original", "不保留原文件", "移走原文件"])

    return {
        "instruction": instruction,
        "inputs": paths,
        "tags": tags,
        "section": section,
        "topic": topic,
        "title": title,
        "date": date_text,
        "issue": wants_issue,
        "export_pdf": wants_pdf,
        "featured": featured,
        "keep_original": keep_original,
        "slugHint": slugify_hint(title or instruction[:32]),
    }
