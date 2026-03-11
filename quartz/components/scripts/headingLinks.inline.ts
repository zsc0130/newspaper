const HEADING_SELECTOR = "h1[id], h2[id], h3[id], h4[id], h5[id], h6[id]"

const registerHeadingCleanup = (fn: () => void) => {
  if (typeof window.addCleanup === "function") {
    window.addCleanup(fn)
  }
}

const jumpToHeading = (heading: HTMLElement) => {
  const id = heading.id
  if (!id) {
    return
  }

  const target = document.getElementById(id)
  if (target) {
    target.scrollIntoView({ block: "start" })
  }

  const hash = `#${id}`
  if (window.location.hash !== hash) {
    history.replaceState(null, "", hash)
  }
}

const setupHeadingLinks = () => {
  for (const node of document.querySelectorAll(HEADING_SELECTOR)) {
    const heading = node as HTMLElement
    const anchor = heading.querySelector(':scope > a[role="anchor"][href^="#"]')
    if (!(anchor instanceof HTMLAnchorElement)) {
      continue
    }

    heading.classList.add("clickable-heading")

    if (heading.dataset.headingLinkBound === "true") {
      continue
    }

    const onClick = (event: MouseEvent) => {
      const target = event.target instanceof Element ? event.target : null
      if (target?.closest("a:not([role='anchor']), button, summary, input, textarea, select")) {
        return
      }
      if (window.getSelection()?.toString()) {
        return
      }
      jumpToHeading(heading)
    }

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Enter" && event.key !== " ") {
        return
      }
      event.preventDefault()
      jumpToHeading(heading)
    }

    heading.dataset.headingLinkBound = "true"
    heading.setAttribute("tabindex", "0")
    heading.addEventListener("click", onClick)
    heading.addEventListener("keydown", onKeyDown)
    registerHeadingCleanup(() => {
      heading.removeEventListener("click", onClick)
      heading.removeEventListener("keydown", onKeyDown)
    })
  }
}

document.addEventListener("nav", setupHeadingLinks)

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupHeadingLinks, { once: true })
} else {
  setupHeadingLinks()
}
