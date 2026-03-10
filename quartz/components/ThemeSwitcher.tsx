// @ts-ignore
import themeSwitcherScript from "./scripts/themeSwitcher.inline"
import styles from "./styles/themeSwitcher.scss"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import { classNames } from "../util/lang"

const THEMES = [
  {
    id: "humanist-newspaper",
    label: "人文报纸",
    note: "暖纸张，版面密集，沉浸阅读",
  },
  {
    id: "research-desk",
    label: "研究编辑台",
    note: "冷静分区，结构清晰，适合研究长文",
  },
  {
    id: "color-guide",
    label: "彩色导读",
    note: "区域更分明，跳读路线更强",
  },
  {
    id: "culture-review",
    label: "文化评论",
    note: "更现代，更杂志，更醒目",
  },
] as const

const ThemeSwitcher: QuartzComponent = ({ displayClass }: QuartzComponentProps) => {
  return (
    <section class={classNames(displayClass, "theme-switcher")}>
      <div class="theme-switcher-head">
        <p class="theme-switcher-kicker">Light Themes</p>
        <p class="theme-switcher-current">
          当前主题 <strong class="theme-current-value">人文报纸</strong>
        </p>
      </div>
      <div class="theme-switcher-grid" role="group" aria-label="Newspaper themes">
        {THEMES.map((theme) => (
          <button
            key={theme.id}
            type="button"
            class="theme-option"
            data-news-theme={theme.id}
            data-theme-label={theme.label}
          >
            <strong>{theme.label}</strong>
            <span>{theme.note}</span>
          </button>
        ))}
      </div>
    </section>
  )
}

ThemeSwitcher.beforeDOMLoaded = themeSwitcherScript
ThemeSwitcher.afterDOMLoaded = themeSwitcherScript
ThemeSwitcher.css = styles

export default (() => ThemeSwitcher) satisfies QuartzComponentConstructor
