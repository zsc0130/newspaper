import fs from "node:fs"
import path from "node:path"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import { classNames } from "../util/lang"
import { FullSlug, resolveRelative } from "../util/path"
import style from "./styles/newspaperHome.scss"

interface ArticleSummary {
  title: string
  description: string
  date: string
  slugPath: string
  section?: string
  topic?: string
  tags?: string[]
}

interface LatestPayload {
  items: ArticleSummary[]
}

interface FeaturedPayload {
  items: ArticleSummary[]
}

interface IssueSummary {
  title: string
  description: string
  date: string
  slugPath: string
  count: number
}

interface IssuesPayload {
  items: IssueSummary[]
}

interface SectionRow {
  section: string
  count: number
  articles: ArticleSummary[]
}

interface SectionsPayload {
  sections: SectionRow[]
}

interface TagRow {
  tag: string
  count: number
  articles: ArticleSummary[]
}

interface TagsPayload {
  tags: TagRow[]
}

interface ArchiveEntry {
  year: string
  month: string
  count: number
}

interface ArchivesPayload {
  entries: ArchiveEntry[]
}

const SITE_ROOT = process.env.QUARTZ_SITE_ROOT ?? process.cwd()
const GENERATED_DIR = path.join(SITE_ROOT, "content", "_generated")

function loadJson<T>(filename: string, fallback: T): T {
  try {
    const filePath = path.join(GENERATED_DIR, filename)
    if (!fs.existsSync(filePath)) {
      return fallback
    }
    const raw = fs.readFileSync(filePath, "utf-8")
    return JSON.parse(raw) as T
  } catch {
    return fallback
  }
}

function labelize(value: string): string {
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
  const NewspaperHome: QuartzComponent = ({ fileData, displayClass }: QuartzComponentProps) => {
    if (fileData.slug !== "index") {
      return null
    }

    const latest = loadJson<LatestPayload>("latest.json", { items: [] }).items
    const featured = loadJson<FeaturedPayload>("featured.json", { items: [] }).items
    const sections = loadJson<SectionsPayload>("sections.json", { sections: [] }).sections
    const tags = loadJson<TagsPayload>("tags.json", { tags: [] }).tags
    const archives = loadJson<ArchivesPayload>("archives.json", { entries: [] }).entries
    const issues = loadJson<IssuesPayload>("issues.json", { items: [] }).items

    const hero = featured[0] ?? latest[0]
    const latestIssue = issues[0]
    const remainingStories = latest.filter((item) => item.slugPath !== hero?.slugPath)
    const supportingStories = remainingStories.slice(0, 2)
    const newsWire = remainingStories.slice(2, 8)
    const sectionRows = sections.slice(0, 3)
    const hotTags = tags.slice(0, 8)
    const visibleTags = hotTags.slice(0, 4)
    const archiveRows = archives.slice(0, 6)
    const currentSlug = (fileData.slug ?? "index") as FullSlug

    return (
      <section class={classNames(displayClass, "newspaper-home")} data-hover-focus-scope="home">
        <div class="masthead-ribbon">
          <div class="ribbon-group">
            <span>AI Edited</span>
            <span>Front Page</span>
            <span>Quartz Desk</span>
          </div>
          <div class="ribbon-group">
            <a class="internal" href={toLink(currentSlug, "articles")}>
              Archive Desk
            </a>
            <a class="internal" href={toLink(currentSlug, "sections")}>
              Sections
            </a>
          </div>
        </div>

        <div class="nameplate">
          <div>
            <p class="newspaper-kicker">Daily Edition</p>
            <h2 class="newspaper-name">The Quartz Chronicle</h2>
            <p class="nameplate-note">A rolling newspaper front page generated from your markdown desk.</p>
          </div>
          <div class="issue-box">
            <p class="issue-label">Lead Date</p>
            <strong>{hero?.date ?? "Pending"}</strong>
            <span>{latestIssue ? `${latestIssue.count} stories in latest issue` : `${latest.length} stories in circulation`}</span>
          </div>
        </div>

        {latestIssue ? (
          <section class="issue-strip">
            <article class="issue-card">
              <p class="eyebrow">Latest Issue</p>
              <h3>
                <a class="internal" href={toLink(currentSlug, latestIssue.slugPath)}>
                  {latestIssue.title}
                </a>
              </h3>
              <p>{latestIssue.description}</p>
              <div class="story-meta">
                <span>{latestIssue.date}</span>
                <span>{latestIssue.count} stories</span>
              </div>
            </article>
          </section>
        ) : null}

        {hero ? (
          <section class="front-grid">
            <article class="banner-story">
              <p class="eyebrow">{hero.section ? labelize(hero.section) : "Lead Edition"}</p>
              <h3>
                <a class="internal" href={toLink(currentSlug, hero.slugPath)}>
                  {hero.title}
                </a>
              </h3>
              <p class="summary">{hero.description}</p>
              <div class="story-meta">
                <span>{hero.date}</span>
                {hero.topic ? (
                  <a class="internal" href={toLink(currentSlug, `topics/${hero.topic}`)}>
                    {labelize(hero.topic)}
                  </a>
                ) : null}
              </div>
            </article>

            <aside class="bulletin-rail">
              <div class="rail-panel">
                <p class="eyebrow">Edition Notes</p>
                <ul>
                  <li>{featured.length > 0 ? `${featured.length} featured lead(s)` : "Lead chosen from latest desk"}</li>
                  <li>{sectionRows.length} active section desk(s)</li>
                  <li>{archives.length > 0 ? `${archives[0].year}-${archives[0].month} is the current archive window` : "Archive will appear after publishing"}</li>
                </ul>
              </div>
              <div class="rail-panel">
                <p class="eyebrow">Topic Watch</p>
                <ul class="compact-list">
                  {hotTags.map((row) => (
                    <li key={row.tag}>
                      <a class="internal" href={toLink(currentSlug, `tags/${row.tag}`)}>
                        {row.tag}
                      </a>
                      <span>{row.count}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </aside>

            <div class="supporting-grid">
              {supportingStories.map((item, index) => (
                <article class="support-story" key={item.slugPath}>
                  <p class="eyebrow">Second Lead {index + 1}</p>
                  <h4>
                    <a class="internal" href={toLink(currentSlug, item.slugPath)}>
                      {item.title}
                    </a>
                  </h4>
                  <p>{item.description}</p>
                </article>
              ))}
            </div>
          </section>
        ) : (
          <article class="home-hero home-empty">No published article yet.</article>
        )}

        {newsWire.length > 0 ? (
          <details class="news-block fold-block wire-block">
            <summary>
              <span>News Wire</span>
              <span>{newsWire.length} items</span>
            </summary>
            <div class="wire-grid">
              {newsWire.map((item) => (
                <article class="wire-card" key={item.slugPath}>
                  <p class="meta">{item.date}</p>
                  <h4>
                    <a class="internal" href={toLink(currentSlug, item.slugPath)}>
                      {item.title}
                    </a>
                  </h4>
                  <p>{item.description}</p>
                </article>
              ))}
            </div>
          </details>
        ) : null}

        <section class="news-block desk-block">
          <h3>Section Desk</h3>
          <div class="desk-grid">
            {sectionRows.map((row) => (
              <article class="desk-card" key={row.section}>
                <div class="desk-header">
                  <h4>
                    <a class="internal" href={toLink(currentSlug, `sections/${row.section}`)}>
                      {labelize(row.section)}
                    </a>
                  </h4>
                  <span>{row.count}</span>
                </div>
                <ul>
                  {row.articles.slice(0, 2).map((item) => (
                    <li key={item.slugPath}>
                      <a class="internal" href={toLink(currentSlug, item.slugPath)}>
                        {item.title}
                      </a>
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </section>

        <details class="news-block fold-block reference-strip">
          <summary>
            <span>Topics & Archive</span>
            <span>{hotTags.length} tags / {archiveRows.length} windows</span>
          </summary>
          <div class="reference-panel">
            <h3>Topics & Tags</h3>
            <ul class="hot-tags">
              {visibleTags.map((row) => (
                <li key={row.tag}>
                  <a class="internal" href={toLink(currentSlug, `tags/${row.tag}`)}>
                    {row.tag}
                  </a>
                  <span>{row.count}</span>
                </li>
              ))}
            </ul>
          </div>
          <div class="reference-panel">
            <h3>Archive</h3>
            <ul class="archives">
              {archiveRows.map((row) => (
                <li key={`${row.year}-${row.month}`}>
                  <a class="internal" href={toLink(currentSlug, `articles/${row.year}/${row.month}`)}>
                    {row.year}-{row.month}
                  </a>
                  <span>{row.count}</span>
                </li>
              ))}
            </ul>
          </div>
        </details>
      </section>
    )
  }

  NewspaperHome.css = style
  return NewspaperHome
}) satisfies QuartzComponentConstructor
