import fs from "node:fs"
import path from "node:path"
import { Root, RootContent } from "hast"
import { ComponentChildren } from "preact"
// @ts-ignore
import readingAidScript from "../scripts/newspaperReading.inline"
// @ts-ignore
import termLensScript from "../scripts/termLens.inline"
import { htmlToJsx } from "../../util/jsx"
import { clone } from "../../util/clone"
import { classNames } from "../../util/lang"
import { FullSlug, resolveRelative } from "../../util/path"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "../types"
import style from "../styles/newspaperArticle.scss"

interface EditorialBlock {
  title: string
  summary: string
  score?: number
  size?: string
}

interface EditorialPayload {
  title: string
  deck: string
  date: string
  section: string
  topic: string
  tags: string[]
  slugPath: string
  url: string
  lead?: EditorialBlock | null
  features?: EditorialBlock[]
  briefs?: EditorialBlock[]
  highlights?: string[]
  keyPoints?: string[]
  takeaways?: string[]
  whyItMatters?: string
  editorNote?: string
  readingTimeMinutes?: number
  priorityMap?: Array<{ title: string; score: number; size: string; rank: number }>
  intro?: string
  source?: string
}

interface ArticleHeading {
  id: string
  text: string
  level: number
}

const SITE_ROOT = process.env.QUARTZ_SITE_ROOT ?? process.cwd()
const LAYOUT_ROOT = path.join(SITE_ROOT, "content", "_generated", "layouts")

function isArticleSlug(slug?: string): boolean {
  return slug?.startsWith("articles/") ?? false
}

function loadEditorial(slug: string): EditorialPayload | null {
  try {
    const filePath = path.join(LAYOUT_ROOT, `${slug}.json`)
    if (!fs.existsSync(filePath)) {
      return null
    }

    return JSON.parse(fs.readFileSync(filePath, "utf-8")) as EditorialPayload
  } catch {
    return null
  }
}

function stripLeadingTitle(tree: Root): Root {
  const nextTree = clone(tree) as Root
  let removed = false

  nextTree.children = nextTree.children.filter((child: RootContent) => {
    if (removed) {
      return true
    }

    if (child.type === "element" && child.tagName === "h1") {
      removed = true
      return false
    }

    return true
  })

  return nextTree
}

function labelize(value?: string): string {
  if (!value) {
    return "General"
  }

  return value
    .split("/")
    .filter((item) => item.length > 0)
    .join(" ")
    .split("-")
    .filter((item) => item.length > 0)
    .map((item) => item[0].toUpperCase() + item.slice(1))
    .join(" ")
}

function toLink(current: FullSlug, slugPath: string): string {
  return resolveRelative(current, slugPath as FullSlug)
}

function nodeText(node: any): string {
  if (!node) {
    return ""
  }

  if (node.type === "text" && typeof node.value === "string") {
    return node.value
  }

  if (!Array.isArray(node.children)) {
    return ""
  }

  return node.children.map((child: any) => nodeText(child)).join("").replace(/\s+/g, " ").trim()
}

function collectHeadings(node: any, bucket: ArticleHeading[] = []): ArticleHeading[] {
  if (!node) {
    return bucket
  }

  if (
    node.type === "element" &&
    (node.tagName === "h2" || node.tagName === "h3") &&
    typeof node.properties?.id === "string"
  ) {
    const text = nodeText(node)
    if (text) {
      bucket.push({
        id: node.properties.id,
        text,
        level: Number(String(node.tagName).replace("h", "")),
      })
    }
  }

  if (Array.isArray(node.children)) {
    for (const child of node.children) {
      collectHeadings(child, bucket)
    }
  }

  return bucket
}

export default (() => {
  const Content: QuartzComponent = ({ fileData, tree, displayClass }: QuartzComponentProps) => {
    const baseClasses: string[] = ["popover-hint", ...(fileData.frontmatter?.cssclasses ?? [])]
    const articleSlug = fileData.slug ?? "index"
    const currentSlug = articleSlug as FullSlug

    if (articleSlug === "index") {
      return null
    }

    if (!isArticleSlug(articleSlug)) {
      const content = htmlToJsx(fileData.filePath!, tree) as ComponentChildren
      return (
        <article class={classNames(displayClass, ...baseClasses)} data-hover-focus-scope="standard">
          {content}
        </article>
      )
    }

    const editorial = loadEditorial(articleSlug)
    const trimmedTree = stripLeadingTitle(tree as Root)
    const content = htmlToJsx(fileData.filePath!, trimmedTree) as ComponentChildren
    const headings = collectHeadings(trimmedTree).slice(0, 8)

    const title = editorial?.title ?? fileData.frontmatter?.title ?? "Untitled Article"
    const deck = editorial?.deck ?? fileData.frontmatter?.description ?? ""
    const dateLabel = editorial?.date ?? String(fileData.frontmatter?.date ?? "")
    const section = editorial?.section ?? String(fileData.frontmatter?.section ?? "notes")
    const topic = editorial?.topic ?? String(fileData.frontmatter?.topic ?? section)
    const tags = editorial?.tags ?? (fileData.frontmatter?.tags as string[]) ?? []
    const intro = editorial?.intro ?? deck
    const lead = editorial?.lead ?? {
      title: "Primary Lead",
      summary: intro || "The full article continues below.",
    }
    const features = editorial?.features ?? []
    const briefs = editorial?.briefs ?? []
    const highlights = editorial?.highlights ?? []
    const keyPoints = editorial?.keyPoints ?? []
    const takeaways = editorial?.takeaways ?? []
    const whyItMatters = editorial?.whyItMatters ?? intro
    const editorNote = editorial?.editorNote ?? deck
    const readingTime = editorial?.readingTimeMinutes ?? 1
    const quickHighlights = (highlights.length > 0 ? highlights : [intro || deck]).filter(Boolean).slice(0, 3)
    const takeawayList = (takeaways.length > 0 ? takeaways : quickHighlights).filter(Boolean).slice(0, 4)

    return (
      <article class={classNames(displayClass, ...baseClasses, "newspaper-article")}>
        <section class="newspaper-banner">
          <p class="edition-kicker">Analysis Edition</p>
          <div class="edition-line">
            <span>{labelize(section)}</span>
            <span>{dateLabel}</span>
            <span>{labelize(topic)}</span>
          </div>
        </section>

        <header class="newspaper-masthead">
          <div class="headline-column">
            <p class="section-label">
              <a class="internal" href={toLink(currentSlug, `sections/${section}`)}>
                {labelize(section)}
              </a>
            </p>
            <h1>{title}</h1>
            {deck ? <p class="deck">{deck}</p> : null}
          </div>

          <aside class="masthead-rail">
            <p class="rail-kicker">Editorial Angle</p>
            <p class="rail-copy">{intro}</p>
            <div class="rail-meta">
              <a class="internal" href={toLink(currentSlug, `topics/${topic}`)}>
                Topic: {labelize(topic)}
              </a>
              <span>Filed {dateLabel}</span>
              <span>{readingTime} min read</span>
            </div>
            {tags.length > 0 ? (
              <ul class="tag-ribbon">
                {tags.slice(0, 6).map((tag) => (
                  <li key={tag}>
                    <a class="internal" href={toLink(currentSlug, `tags/${tag}`)}>
                      {tag}
                    </a>
                  </li>
                ))}
              </ul>
            ) : null}
          </aside>
        </header>

        <section class="reader-guide">
          <article class="guide-card guide-intro">
            <p class="story-kicker">Quick Guide</p>
            <h2>先看这里</h2>
            <p>{whyItMatters || intro || deck || "先抓住主题、重点与跳读路线，再进入全文。"}</p>
          </article>

          <article class="guide-card">
            <p class="story-kicker">抓住这几件事</p>
            <ol class="guide-points">
              {takeawayList.map((item, index) => (
                <li key={`essential-${index}`}>{item}</li>
              ))}
            </ol>
          </article>

          <article class="guide-card guide-jumps">
            <p class="story-kicker">跳读地图</p>
            <div class="guide-progress">
              <div class="reading-progress-track" aria-hidden="true">
                <span class="reading-progress-fill"></span>
              </div>
              <div class="guide-progress-meta">
                <strong class="reading-progress-value">0%</strong>
                <span class="reading-current">导读区</span>
              </div>
            </div>
            <ol class="guide-jump-list">
              {headings.length > 0 ? (
                headings.map((heading) => (
                  <li class={`level-${heading.level}`} key={heading.id}>
                    <a href={`#${heading.id}`} class="internal" data-target={heading.id}>
                      {heading.text}
                    </a>
                  </li>
                ))
              ) : (
                quickHighlights.map((item, index) => <li key={`highlight-${index}`}>{item}</li>)
              )}
            </ol>
          </article>
        </section>

        <section class="newspaper-front">
          <article class="lead-story">
            <p class="story-kicker">Lead Story</p>
            <h2>{lead.title}</h2>
            <p>{lead.summary}</p>
          </article>

          {features.length > 0 ? (
            <div class="feature-strip">
              {features.map((feature, index) => (
                <article class="feature-card" key={`${feature.title}-${index}`}>
                  <p class="story-kicker">Feature {index + 1}</p>
                  <h3>{feature.title}</h3>
                  <p>{feature.summary}</p>
                </article>
              ))}
            </div>
          ) : null}

          <aside class="briefing-rail">
            <div class="briefing-block">
              <p class="story-kicker">Highlights</p>
              <ul>
                {quickHighlights.map((item, index) => (
                  <li key={`highlight-${index}`}>{item}</li>
                ))}
              </ul>
            </div>

            {editorNote ? (
              <div class="briefing-block">
                <p class="story-kicker">Editor Note</p>
                <p>{editorNote}</p>
              </div>
            ) : null}

            {keyPoints.length > 0 ? (
              <div class="briefing-block">
                <p class="story-kicker">Key Points</p>
                <ol>
                  {keyPoints.map((item, index) => (
                    <li key={`key-${index}`}>{item}</li>
                  ))}
                </ol>
              </div>
            ) : null}
          </aside>
        </section>

        {briefs.length > 0 ? (
          <details class="briefs-details">
            <summary>
              <div>
                <p class="story-kicker">Secondary Desk</p>
                <strong>延伸线索与次要版块</strong>
              </div>
              <span>{briefs.length} brief{briefs.length > 1 ? "s" : ""}</span>
            </summary>
            <div class="brief-grid">
              {briefs.map((brief, index) => (
                <article class="brief-card" key={`${brief.title}-${index}`}>
                  <p class="story-kicker">Brief {index + 1}</p>
                  <h3>{brief.title}</h3>
                  <p>{brief.summary}</p>
                </article>
              ))}
            </div>
          </details>
        ) : null}

        <section class="newspaper-body">
          <div class="body-sidebar">
            <div class="sidebar-panel progress-panel">
              <p class="story-kicker">Reading Progress</p>
              <div class="reading-progress-track" aria-hidden="true">
                <span class="reading-progress-fill"></span>
              </div>
              <div class="progress-meta">
                <strong class="reading-progress-value">0%</strong>
                <span class="reading-current">正文开篇</span>
              </div>
            </div>

            {headings.length > 0 ? (
              <div class="sidebar-panel jump-panel">
                <p class="story-kicker">Jump Map</p>
                <ol class="article-jump-list">
                  {headings.map((heading) => (
                    <li class={`level-${heading.level}`} key={`sidebar-${heading.id}`}>
                      <a href={`#${heading.id}`} class="internal" data-target={heading.id}>
                        {heading.text}
                      </a>
                    </li>
                  ))}
                </ol>
              </div>
            ) : null}

            <div class="sidebar-panel term-lens-panel" data-term-lens-panel>
              <p class="story-kicker">Term Lens</p>
              <strong class="term-lens-title">悬停术语</strong>
              <p class="term-lens-definition">把鼠标停在正文里的术语上，这里会出现一句解释。</p>
              <p class="term-lens-note">优先识别方法名、缩写、轨迹与学习相关常用词。</p>
            </div>

            <div class="sidebar-panel">
              <p class="story-kicker">Section Desk</p>
              <a class="internal" href={toLink(currentSlug, `sections/${section}`)}>
                Open {labelize(section)}
              </a>
            </div>
            <div class="sidebar-panel">
              <p class="story-kicker">Topic Desk</p>
              <a class="internal" href={toLink(currentSlug, `topics/${topic}`)}>
                Open {labelize(topic)}
              </a>
            </div>
          </div>

          <div class="full-report">
            <div class="report-header">
              <p class="story-kicker">Full Report</p>
              <h2>Complete Article</h2>
            </div>
            <div class="article-body-copy" data-hover-focus-scope="article">
              {content}
            </div>
          </div>
        </section>
      </article>
    )
  }

  Content.css = style
  Content.beforeDOMLoaded = `${readingAidScript}\n${termLensScript}`
  Content.afterDOMLoaded = `${readingAidScript}\n${termLensScript}`
  return Content
}) satisfies QuartzComponentConstructor
