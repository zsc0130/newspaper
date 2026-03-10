const NEWS_THEME_STORAGE_KEY = "newspaper-light-theme"
const NEWS_THEME_DEFAULT = "humanist-newspaper"
const NEWS_THEME_LABELS: Record<string, string> = {
  "humanist-newspaper": "人文报纸",
  "research-desk": "研究编辑台",
  "color-guide": "彩色导读",
  "culture-review": "文化评论",
}

const readNewsTheme = (): string => {
  try {
    const stored = localStorage.getItem(NEWS_THEME_STORAGE_KEY)
    if (stored && NEWS_THEME_LABELS[stored]) {
      return stored
    }
  } catch {
    // ignore storage failures
  }

  return NEWS_THEME_DEFAULT
}

const applyNewsTheme = (theme: string) => {
  const resolved = NEWS_THEME_LABELS[theme] ? theme : NEWS_THEME_DEFAULT
  document.documentElement.setAttribute("saved-theme", "light")
  document.documentElement.setAttribute("data-news-theme", resolved)

  try {
    localStorage.setItem(NEWS_THEME_STORAGE_KEY, resolved)
    localStorage.setItem("theme", "light")
  } catch {
    // ignore storage failures
  }

  for (const node of document.getElementsByClassName("theme-current-value")) {
    node.textContent = NEWS_THEME_LABELS[resolved]
  }

  for (const button of document.querySelectorAll(".theme-option")) {
    const element = button as HTMLButtonElement
    const isActive = element.dataset.newsTheme === resolved
    element.classList.toggle("is-active", isActive)
    element.setAttribute("aria-pressed", isActive ? "true" : "false")
  }
}

const bindThemeSwitcher = () => {
  applyNewsTheme(readNewsTheme())

  for (const button of document.querySelectorAll(".theme-option")) {
    const element = button as HTMLButtonElement
    if (element.dataset.themeBound === "true") {
      continue
    }

    const handleClick = () => {
      applyNewsTheme(element.dataset.newsTheme ?? NEWS_THEME_DEFAULT)
    }

    element.dataset.themeBound = "true"
    element.addEventListener("click", handleClick)
    if (typeof window.addCleanup === "function") {
      window.addCleanup(() => element.removeEventListener("click", handleClick))
    }
  }
}

applyNewsTheme(readNewsTheme())
document.addEventListener("nav", bindThemeSwitcher)

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", bindThemeSwitcher, { once: true })
} else {
  bindThemeSwitcher()
}
