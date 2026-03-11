# NewsPaper

This project is a Quartz 4 site plus an automated publishing pipeline for turning markdown, LaTeX, plain text, or a small bundle of source files into a newspaper-style website.
You can publish from a source file or instruction with one command, and it will:

- normalize/complete frontmatter,
- archive article to `content/articles/YYYY/MM/slug.md`,
- optionally group several stories into `content/issues/YYYY/MM/slug.md`,
- rebuild homepage/tag/section/archive data,
- generate editorial layout metadata,
- optionally export printable PDFs,
- run `npx quartz build` automatically.

## 1) Project Purpose

Turn AI-generated markdown into a humanist, modern newspaper-style Quartz site with minimal manual work.

## 2) Requirements

- Node.js: `>=22`
- npm: `>=10.9.2`
- Python: `>=3.9`
- Python PDF packages: `reportlab`, `pypdf`, `pdfplumber`

## 3) Install

```bash
npm install
python3 -m pip install reportlab pypdf pdfplumber
```

If you want the generated data to match the committed sample content immediately:

```bash
python3 tools/rebuild_indexes.py
```

## 4) Initialize

```bash
python3 tools/rebuild_indexes.py
```

This ensures all generated data files exist under `content/_generated/`.

## 5) One-Command Publish

### Simplest entry

```bash
./publish /path/to/project/b.md
```

Natural-language entry also works:

```bash
./publish "把 /path/to/project/b.md 变成报纸并导出pdf"
```

Multiple file inputs automatically become one issue:

```bash
./publish /path/to/project/a.md /path/to/project/b.tex --title "March Research Edition" --export-pdf
```

You can also use the globally installed command from any directory or any CLI:

```bash
newspaper-publish /path/to/project/b.md
```

For future AI use inside this workspace, the intended natural-language mapping is:

```text
把 /path/to/project/b.md 变成报纸
```

That should be treated as equivalent to:

```bash
cd /Users/joechou/Documents/mpa_ws/mNew/NewsPaper
./publish /path/to/project/b.md
```

This command auto-infers section, tags, and topic, keeps the source file by default, and writes the resulting newspaper site under:

```text
/path/to/project/newspaper/
```

### A. Publish from markdown file

```bash
python3 tools/publish_from_md.py --input latest.md --section learning --tags rl,policy-gradient
```

If the input markdown is outside this `NewsPaper` workspace, the publisher will automatically create and update a per-project site at `<source-project>/newspaper/`.
Example:

```bash
python3 tools/publish_from_md.py --input /path/to/project/b.md
```

This will write the article and built site under:

```text
/path/to/project/newspaper/
```

Optional flags:

- `--title`
- `--date` (`YYYY-MM-DD`)
- `--featured`
- `--topic`
- `--export-pdf`
- `--keep-original` (copy source into `inbox/processed/` instead of moving)
- `--site-root` (override target site root explicitly)

### B. Publish from text

```bash
python3 tools/publish_from_text.py --title "策略梯度笔记" --text "这里是正文" --section learning --tags rl,policy-gradient
```

Optional flags:

- `--date`
- `--featured`
- `--topic`
- `--export-pdf`

### C. Publish from LaTeX

```bash
python3 tools/publish_from_tex.py --input draft.tex --export-pdf
```

Optional flags:

- `--section`
- `--tags`
- `--title`
- `--date`
- `--featured`
- `--topic`
- `--keep-original`
- `--site-root`

### D. Publish multiple sources as one issue

```bash
python3 tools/publish_issue.py note.md derivation.tex --title "March Research Edition" --keep-original --export-pdf
```

### E. Natural-language publish

```bash
python3 tools/publish_natural.py "把 /path/to/project/note.md 变成报纸并导出pdf"
```

### F. Export PDF from existing content

```bash
python3 tools/export_pdf.py --article content/articles/2026/03/example.md
python3 tools/export_pdf.py --latest-issue
```

### G. Shell shortcut

```bash
./publish_newspaper.sh latest.md learning rl,policy-gradient
```

## 6) Build / Serve

```bash
npx quartz build
npx quartz build --serve
```

or via npm scripts:

```bash
npm run build
npm run serve
```

## 6.1) Move To Another Computer

Clone the repository and run:

```bash
npm install
python3 tools/rebuild_indexes.py
npx quartz build
```

If you want to keep using the shortest command on another machine, run from the repo root:

```bash
./publish /absolute/path/to/your.md
```

The global `newspaper-publish` shim is optional. If you want it on another machine too, just symlink the local `publish` script into a directory on your `PATH`.

## 6.2) Deploy To GitHub Pages

This repository now includes:

- `.github/workflows/deploy-pages.yml`

Recommended setup:

1. Push the repository to `main`
2. In GitHub, open `Settings -> Pages`
3. Set the source to `GitHub Actions`
4. Push again or run the workflow manually

The intended Pages URL for this repository is:

```text
https://zsc0130.github.io/newspaper
```

## 7) Directory Structure

```text
content/
  index.md
  articles/
    YYYY/
      MM/
        article-slug.md
  issues/
    YYYY/
      MM/
        edition-slug.md
  sections/
    learning.md
    coding.md
    research.md
    notes.md
  topics/
    rl.md
    llm.md
    engineering.md
  _generated/
    latest.json
    archives.json
    tags.json
    sections.json
    featured.json
    issues.json
    layouts/
      articles/YYYY/MM/slug.json

inbox/
  processed/

output/
  pdf/

tools/
  editorial_ai.py
  publish_lib.py
  publish_from_md.py
  publish_from_tex.py
  publish_from_text.py
  publish_issue.py
  publish_natural.py
  export_pdf.py
  rebuild_indexes.py

publish_newspaper.sh
```

## 8) Frontmatter Standard

Every published article is normalized to:

```yaml
---
title:
description:
date:
tags:
section:
topic:
slug:
featured:
draft:
---
```

Rules implemented:

- `title`: from `# H1` first, or CLI override
- `description`: extracted summary (120-180 chars target)
- `date`: defaults to today (`YYYY-MM-DD`)
- `tags`: comma list, normalized to kebab style
- `section`: from CLI, default `notes`
- `topic`: CLI > frontmatter > first tag > section
- `slug`: stable URL-safe slug (Chinese-safe fallback hash)
- `featured`: default `false`, can set `--featured`
- `draft`: default `false`

## 9) Generated Data

`tools/rebuild_indexes.py` scans all articles and writes:

- `content/_generated/latest.json`
- `content/_generated/archives.json`
- `content/_generated/tags.json`
- `content/_generated/sections.json`
- `content/_generated/featured.json`
- `content/_generated/issues.json`
- `content/_generated/layouts/articles/YYYY/MM/slug.json`

Sorting is by `date` descending with fallback logic for missing fields.
Malformed single-file frontmatter will not break full-site index rebuild.

## 10) Newspaper Mode

Article pages now render in a newspaper-style layout instead of a plain blog post layout:

- headline masthead
- lead story block
- secondary feature blocks
- brief cards
- why-it-matters intro
- editor note
- reading-time hint
- hover-focus reading aid
- section/topic rail
- full report area

The publisher also generates editorial layout data automatically from the markdown structure.
By default, `##` headings are treated as candidate story blocks and ranked for visual priority.

If you want to guide the AI/editorial layout more explicitly, you can mark section headings like:

```md
## [P1] 核心研究问题
## [P2] 主要挑战
## [P3] 背景
```

Meaning:

- `P1`: strongest priority, likely becomes lead story
- `P2`: secondary priority, likely becomes feature block
- `P3`: lower priority, more likely to become brief/background material

## 11) Extra Modes

The current pipeline now supports:

- `markdown -> article`
- `latex -> article`
- `multiple files -> issue`
- `article -> pdf`
- `issue -> pdf`
- `natural language -> publish command`

LaTeX input is converted into markdown before publication, with support for:

- `\\title`
- `\\section / \\subsection`
- list environments
- common inline emphasis commands
- inline and display math blocks

## 12) Hover Focus Reading Aid

The left sidebar includes a `Hover Focus` panel with:

- sentence-level hover highlighting
- soft light-only highlight colors
- slight text enlargement on hover
- a larger custom pointer cursor for visual tracking
- `Alt/Option` lock for the current sentence and `Esc` to release it
- gentle local de-emphasis for surrounding text so the current line stands out without flattening the whole page
- term hover explanations in the article sidebar via `Term Lens`

This is intended as an ADHD-friendly reading aid for dense pages and long articles.

## 13) AI-Agent Integration

Any local AI agent can call these stable CLI interfaces:

- publish markdown:
  - `python3 tools/publish_from_md.py --input <file> --section <section> --tags <tags>`
- publish LaTeX:
  - `python3 tools/publish_from_tex.py --input <file.tex> --export-pdf`
- publish plain text:
  - `python3 tools/publish_from_text.py --title <title> --text <text> --section <section> --tags <tags>`
- publish one issue from multiple sources:
  - `python3 tools/publish_issue.py <file-a> <file-b> --title <issue-title>`
- publish from natural language:
  - `python3 tools/publish_natural.py "把 <file> 变成报纸并导出pdf"`
- export existing PDF:
  - `python3 tools/export_pdf.py --latest-issue`
- rebuild all indexes:
  - `python3 tools/rebuild_indexes.py`

Each publish command returns JSON including output path, slug, collision handling, and build status.

An AI agent only needs to know one of these:

- `./publish /absolute/path/to/file.md`
- `newspaper-publish /absolute/path/to/file.md`

If the source markdown lives outside this repository, output still goes to the source project's own:

```text
<source-project>/newspaper/
```

## 14) FAQ

### Q1: Build fails with `npx quartz build` not found or missing deps

Run:

```bash
npm install
```

### Q2: Same slug already exists

Publisher auto-appends numeric suffix (`-2`, `-3`, ...). Original files are never overwritten.

### Q3: Chinese title has no ASCII slug

System uses deterministic fallback (`article-<hash>`), still URL-safe and stable.

### Q4: Input markdown location is messy

Publisher always writes canonical output to `content/articles/YYYY/MM/slug.md` and archives source into `inbox/processed/`.

### Q5: I pushed the repo, but Pages still doesn't publish

Check:

1. The default branch is `main`
2. GitHub Pages source is set to `GitHub Actions`
3. `npm install` succeeds in CI
4. `tools/rebuild_indexes.py` runs without local-only paths

### Q6: PDF export fails

Check:

1. `reportlab`, `pypdf`, and `pdfplumber` are installed
2. the target article or issue markdown file already exists
3. the output directory `<site-root>/output/pdf/` is writable
