const LEFT_STORAGE_KEY = "quartz-left-sidebar"
const RIGHT_STORAGE_KEY = "quartz-right-sidebar"
let leftSidebarOpen = false
let rightSidebarOpen = false
let escapeHandlerBound = false

const registerCleanup = (fn: () => void) => {
  if (typeof window.addCleanup === "function") {
    window.addCleanup(fn)
  }
}

const saveState = (key: string, mode: "open" | "closed") => {
  try {
    localStorage.setItem(key, mode)
  } catch {
    // ignore storage failures in local/file contexts
  }
}

const readState = (key: string): "open" | "closed" => {
  try {
    return localStorage.getItem(key) === "open" ? "open" : "closed"
  } catch {
    return "closed"
  }
}

const syncDocumentState = () => {
  document.documentElement.setAttribute("left-sidebar", leftSidebarOpen ? "open" : "closed")
  document.documentElement.setAttribute("right-sidebar", rightSidebarOpen ? "open" : "closed")
}

const setDrawerState = (side: "left" | "right", mode: "open" | "closed") => {
  if (side === "left") {
    leftSidebarOpen = mode === "open"
    if (leftSidebarOpen) {
      rightSidebarOpen = false
    }
  } else {
    rightSidebarOpen = mode === "open"
    if (rightSidebarOpen) {
      leftSidebarOpen = false
    }
  }

  syncDocumentState()
  saveState(LEFT_STORAGE_KEY, leftSidebarOpen ? "open" : "closed")
  saveState(RIGHT_STORAGE_KEY, rightSidebarOpen ? "open" : "closed")
}

const closeAllDrawers = () => {
  leftSidebarOpen = false
  rightSidebarOpen = false
  syncDocumentState()
  saveState(LEFT_STORAGE_KEY, "closed")
  saveState(RIGHT_STORAGE_KEY, "closed")
}

const setupSidebarDrawer = () => {
  const leftToggleButtons = document.getElementsByClassName("sidebar-drawer-toggle-left")
  const rightToggleButtons = document.getElementsByClassName("sidebar-drawer-toggle-right")
  const scrimButtons = document.getElementsByClassName("sidebar-drawer-scrim")

  const toggleLeft = () => {
    setDrawerState("left", leftSidebarOpen ? "closed" : "open")
  }

  const toggleRight = () => {
    setDrawerState("right", rightSidebarOpen ? "closed" : "open")
  }

  const close = () => {
    closeAllDrawers()
  }

  const closeOnEscape = (event: KeyboardEvent) => {
    if (event.key === "Escape") {
      close()
    }
  }

  for (const button of leftToggleButtons) {
    if ((button as HTMLElement).dataset.drawerBound === "true") {
      continue
    }

    ;(button as HTMLElement).dataset.drawerBound = "true"
    button.addEventListener("click", toggleLeft)
    registerCleanup(() => button.removeEventListener("click", toggleLeft))
  }

  for (const button of rightToggleButtons) {
    if ((button as HTMLElement).dataset.drawerBound === "true") {
      continue
    }

    ;(button as HTMLElement).dataset.drawerBound = "true"
    button.addEventListener("click", toggleRight)
    registerCleanup(() => button.removeEventListener("click", toggleRight))
  }

  for (const scrim of scrimButtons) {
    if ((scrim as HTMLElement).dataset.drawerBound === "true") {
      continue
    }

    ;(scrim as HTMLElement).dataset.drawerBound = "true"
    scrim.addEventListener("click", close)
    registerCleanup(() => scrim.removeEventListener("click", close))
  }

  if (!escapeHandlerBound) {
    document.addEventListener("keydown", closeOnEscape)
    registerCleanup(() => document.removeEventListener("keydown", closeOnEscape))
    escapeHandlerBound = true
  }

  leftSidebarOpen = readState(LEFT_STORAGE_KEY) === "open"
  rightSidebarOpen = !leftSidebarOpen && readState(RIGHT_STORAGE_KEY) === "open"
  syncDocumentState()
}

document.addEventListener("nav", setupSidebarDrawer)

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupSidebarDrawer, { once: true })
} else {
  setupSidebarDrawer()
}
