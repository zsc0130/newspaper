// @ts-ignore
import sidebarDrawerScript from "./scripts/sidebarDrawer.inline"
import style from "./styles/sidebarDrawer.scss"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import { classNames } from "../util/lang"

const isArticlePage = (slug?: string) => slug?.startsWith("articles/") ?? false

const SidebarDrawer: QuartzComponent = ({ displayClass, fileData }: QuartzComponentProps) => {
  const articlePage = isArticlePage(fileData.slug)
  const showRightDrawer = fileData.slug !== "index" && !articlePage
  const leftLabel = articlePage ? "目录" : "导航"
  const rightLabel = fileData.slug === "index" ? "导引" : "工具"

  return (
    <>
      <button
        class={classNames(displayClass, "sidebar-drawer-toggle", "sidebar-drawer-toggle-left")}
        type="button"
        aria-label={leftLabel}
        title={leftLabel}
      >
        <span class="drawer-icon" aria-hidden="true">
          <span class="drawer-icon-line"></span>
          <span class="drawer-icon-line"></span>
          <span class="drawer-icon-line"></span>
        </span>
        <span class="drawer-label">{leftLabel}</span>
      </button>
      {showRightDrawer ? (
        <button
          class={classNames(displayClass, "sidebar-drawer-toggle", "sidebar-drawer-toggle-right")}
          type="button"
          aria-label={rightLabel}
          title={rightLabel}
        >
          <span class="drawer-icon" aria-hidden="true">
            <span class="drawer-icon-line"></span>
            <span class="drawer-icon-line"></span>
            <span class="drawer-icon-line"></span>
          </span>
          <span class="drawer-label">{rightLabel}</span>
        </button>
      ) : null}
      <button
        class={classNames(displayClass, "sidebar-drawer-scrim")}
        type="button"
        aria-label="Close navigation drawer"
        title="Close navigation drawer"
      />
    </>
  )
}

SidebarDrawer.beforeDOMLoaded = sidebarDrawerScript
SidebarDrawer.afterDOMLoaded = sidebarDrawerScript
SidebarDrawer.css = style

export default (() => SidebarDrawer) satisfies QuartzComponentConstructor
