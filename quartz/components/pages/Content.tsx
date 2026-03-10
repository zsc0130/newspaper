import fs from "node:fs"
import path from "node:path"
import { Root, RootContent } from "hast"
import { ComponentChildren } from "preact"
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
  intro?: string
  source?: string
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
      return <article class={classNames(displayClass, ...baseClasses)}>{content}</article>
    }

    const editorial = loadEditorial(articleSlug)
    const trimmedTree = stripLeadingTitle(tree as Root)
    const content = htmlToJsx(fileData.filePath!, trimmedTree) as ComponentChildren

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
                {(highlights.length > 0 ? highlights : [intro]).map((item, index) => (
                  <li key={`highlight-${index}`}>{item}</li>
                ))}
              </ul>
            </div>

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
          <section class="brief-grid">
            {briefs.map((brief, index) => (
              <article class="brief-card" key={`${brief.title}-${index}`}>
                <p class="story-kicker">Brief {index + 1}</p>
                <h3>{brief.title}</h3>
                <p>{brief.summary}</p>
              </article>
            ))}
          </section>
        ) : null}

        <section class="newspaper-body">
          <div class="body-sidebar">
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
            <div class="article-body-copy">{content}</div>
          </div>
        </section>
      </article>
    )
  }

  Content.css = style
  return Content
}) satisfies QuartzComponentConstructor
