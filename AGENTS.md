# NewsPaper Agent Guide

This workspace is a publishing engine for turning one markdown file into one newspaper-style article site entry.

Assume the repository root is the current working directory when following these instructions.

## Default Command

When the user says anything like:

- `把 /some/project/b.md 变成报纸`
- `把这个 md 发成报纸文章`
- `发布这篇 md 到报纸站点`

you should default to running:

```bash
cd <repo-root>
./publish /absolute/path/to/file.md
```

## Behavior Rules

- Treat one markdown file as one newspaper article.
- If the markdown file is outside this workspace, output should go to the source project's own site root:
  - `<source-project>/newspaper/`
- Keep the original source file by default.
- Let the publisher auto-infer section, tags, and topic unless the user explicitly provides them.
- After publishing, report these JSON fields back to the user:
  - `output`
  - `siteRoot`
  - `slug`
  - `build.success`

## Output Layout

The published article should end up under:

```text
<source-project>/newspaper/content/articles/YYYY/MM/slug.md
```

The built static site should end up under:

```text
<source-project>/newspaper/public/
```

## If The User Gives More Control

If the user explicitly specifies section/tags/topic, use:

```bash
python3 tools/publish_from_md.py --input /absolute/path/to/file.md --section <section> --tags <tag1,tag2> --topic <topic> --keep-original
```

If the user wants the original file moved into the archive instead of preserved, use:

```bash
./publish /absolute/path/to/file.md --move-original
```
