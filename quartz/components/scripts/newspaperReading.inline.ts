const registerReadingCleanup = (fn: () => void) => {
  if (typeof window.addCleanup === "function") {
    window.addCleanup(fn)
  }
}

const setupNewspaperReading = () => {
  const article = document.querySelector(".newspaper-article") as HTMLElement | null
  const articleBody = article?.querySelector(".article-body-copy") as HTMLElement | null
  if (!article || !articleBody || article.dataset.readingAidBound === "true") {
    return
  }
  article.dataset.readingAidBound = "true"

  const progressFills = [...document.querySelectorAll(".reading-progress-fill")] as HTMLElement[]
  const progressValues = [...document.querySelectorAll(".reading-progress-value")] as HTMLElement[]
  const currentLabels = [...document.querySelectorAll(".reading-current")] as HTMLElement[]
  const jumpLinks = [...document.querySelectorAll("[data-target]")] as HTMLAnchorElement[]

  const headingMap = new Map<string, HTMLElement>()
  jumpLinks.forEach((link) => {
    const targetId = link.dataset.target
    if (!targetId || headingMap.has(targetId)) {
      return
    }

    const target = document.getElementById(targetId)
    if (target) {
      headingMap.set(targetId, target)
    }
  })

  let ticking = false

  const update = () => {
    ticking = false
    const viewportHeight = window.innerHeight || 1
    const top = window.scrollY + articleBody.getBoundingClientRect().top
    const bottom = top + articleBody.offsetHeight
    const marker = window.scrollY + viewportHeight * 0.28
    const travel = Math.max(bottom - top, 1)
    const rawProgress = (marker - top) / travel
    const clampedProgress = Math.max(0, Math.min(1, rawProgress))
    const label = `${Math.round(clampedProgress * 100)}%`

    progressFills.forEach((el) => {
      el.style.width = `${Math.round(clampedProgress * 100)}%`
    })
    progressValues.forEach((el) => {
      el.textContent = label
    })

    let currentHeading = "导读区"
    let currentTarget = ""
    for (const [id, heading] of headingMap.entries()) {
      const headingTop = window.scrollY + heading.getBoundingClientRect().top
      if (headingTop - marker <= 24) {
        currentHeading = (heading.textContent ?? "").trim() || currentHeading
        currentTarget = id
      }
    }

    currentLabels.forEach((el) => {
      el.textContent = currentHeading
    })

    jumpLinks.forEach((link) => {
      link.classList.toggle("is-active", link.dataset.target === currentTarget)
    })
  }

  const onScroll = () => {
    if (ticking) {
      return
    }
    ticking = true
    window.requestAnimationFrame(update)
  }

  window.addEventListener("scroll", onScroll, { passive: true })
  window.addEventListener("resize", onScroll)
  registerReadingCleanup(() => {
    window.removeEventListener("scroll", onScroll)
    window.removeEventListener("resize", onScroll)
    delete article.dataset.readingAidBound
  })

  update()
}

document.addEventListener("nav", setupNewspaperReading)

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupNewspaperReading, { once: true })
} else {
  setupNewspaperReading()
}
