// @ts-ignore
import sidebarDrawerScript from "./scripts/sidebarDrawer.inline"
import style from "./styles/sidebarDrawer.scss"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import { classNames } from "../util/lang"

const isArticlePage = (slug?: string) => slug?.startsWith("articles/") ?? false

const SidebarDrawer: QuartzComponent = ({ displayClass, fileData }: QuartzComponentProps) => {
  const showRightDrawer = fileData.slug !== "index" && !isArticlePage(fileData.slug)

  return (
    <>
      <button
        class={classNames(displayClass, "sidebar-drawer-toggle", "sidebar-drawer-toggle-left")}
        type="button"
        aria-label="Toggle navigation drawer"
        title="Toggle navigation drawer"
      >
        <span></span>
        <span></span>
        <span></span>
      </button>
      {showRightDrawer ? (
        <button
          class={classNames(displayClass, "sidebar-drawer-toggle", "sidebar-drawer-toggle-right")}
          type="button"
          aria-label="Toggle utility drawer"
          title="Toggle utility drawer"
        >
          <span></span>
          <span></span>
          <span></span>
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
