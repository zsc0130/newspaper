const HOVER_FOCUS_MODE_KEY = "newspaper-hover-focus-mode"
const HOVER_FOCUS_COLOR_KEY = "newspaper-hover-focus-color"
const DEFAULT_MODE = "off"
const DEFAULT_COLOR = "sand"
const HOVER_UNIT_SELECTOR = ".hover-focus-unit"
const HOVER_SCOPE_SELECTOR = "[data-hover-focus-scope]"
const MODE_LABELS: Record<string, string> = {
  on: "开启",
  off: "关闭",
}
const COLOR_LABELS: Record<string, string> = {
  sand: "柔沙",
  sage: "薄荷",
  rose: "玫瑰",
  sky: "天青",
}
const BLOCK_SELECTOR = "p, li, blockquote, h1, h2, h3, h4, figcaption"
const SKIP_SELECTOR = [
  ".hover-focus-controls",
  ".theme-switcher",
  ".tag-ribbon",
  ".story-meta",
  ".compact-list",
  ".hot-tags",
  ".archives",
  ".guide-jump-list",
  ".article-jump-list",
  ".drawer-label",
  ".issue-box",
  ".hover-focus-unit",
  "code",
  "pre",
  "kbd",
  "samp",
  "textarea",
  "button",
  "summary",
  "script",
  "style",
  ".katex",
]
const LOCK_LABELS = {
  free: "未锁定",
  locked: "已锁定",
}

const hoverFocusState: {
  activeUnit: HTMLElement | null
  activeScope: HTMLElement | null
  activeBlock: HTMLElement | null
  lockedUnit: HTMLElement | null
} = {
  activeUnit: null,
  activeScope: null,
  activeBlock: null,
  lockedUnit: null,
}

const registerHoverFocusCleanup = (fn: () => void) => {
  if (typeof window.addCleanup === "function") {
    window.addCleanup(fn)
  }
}

const readStoredValue = (key: string, fallback: string): string => {
  try {
    const stored = localStorage.getItem(key)
    return stored || fallback
  } catch {
    return fallback
  }
}

const saveStoredValue = (key: string, value: string) => {
  try {
    localStorage.setItem(key, value)
  } catch {
    // ignore storage failures
  }
}

const splitReadableUnits = (text: string): string[] => {
  if (!text.trim()) {
    return [text]
  }

  const units: string[] = []
  let current = ""
  let readableLength = 0
  const hardBreaks = new Set(["。", "！", "？", "!", "?", "；", ";"])
  const softBreaks = new Set(["，", ",", "、", "：", ":"])
  const closers = new Set(["”", "’", '"', "'", "」", "』", ")", "）", "]", "】"])

  const flush = () => {
    if (!current) return
    units.push(current)
    current = ""
    readableLength = 0
  }

  for (let index = 0; index < text.length; index += 1) {
    const char = text[index]
    current += char
    if (!/\s/.test(char)) {
      readableLength += 1
    }

    const shouldHardBreak = hardBreaks.has(char)
    const shouldSoftBreak = softBreaks.has(char) && readableLength >= 18
    if (shouldHardBreak || shouldSoftBreak) {
      while (index + 1 < text.length && closers.has(text[index + 1])) {
        current += text[index + 1]
        index += 1
      }
      flush()
    }
  }

  flush()
  return units.length > 0 ? units : [text]
}

const shouldSkipTextNode = (node: Text): boolean => {
  const parent = node.parentElement
  if (!parent) {
    return true
  }

  return SKIP_SELECTOR.some((selector) => parent.closest(selector) !== null)
}

const wrapTextNodeUnits = (node: Text) => {
  const rawText = node.textContent ?? ""
  if (!rawText.trim()) {
    return
  }

  const units = splitReadableUnits(rawText)
  if (units.length === 1 && units[0] === rawText && rawText.trim().length < 5) {
    return
  }

  const fragment = document.createDocumentFragment()
  units.forEach((unit) => {
    if (!unit.trim()) {
      fragment.appendChild(document.createTextNode(unit))
      return
    }

    const span = document.createElement("span")
    span.className = "hover-focus-unit"
    span.textContent = unit
    fragment.appendChild(span)
  })

  node.replaceWith(fragment)
}

const decorateHoverScope = (scope: Element) => {
  const blocks = scope.matches(BLOCK_SELECTOR)
    ? [scope as HTMLElement]
    : [...scope.querySelectorAll(BLOCK_SELECTOR)] as HTMLElement[]

  blocks.forEach((block) => {
    if (block.dataset.hoverFocusDecorated === "true") {
      return
    }
    block.dataset.hoverFocusDecorated = "true"
    block.classList.add("hover-focus-block")

    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT)
    const nodes: Text[] = []
    let currentNode = walker.nextNode()
    while (currentNode) {
      if (currentNode.nodeType === Node.TEXT_NODE && !shouldSkipTextNode(currentNode as Text)) {
        nodes.push(currentNode as Text)
      }
      currentNode = walker.nextNode()
    }

    nodes.forEach((node) => wrapTextNodeUnits(node))
  })
}

const resolveMode = () => document.documentElement.getAttribute("data-hover-focus") ?? DEFAULT_MODE

const updateLockStatus = () => {
  const status = hoverFocusState.lockedUnit ? "locked" : "free"
  document.documentElement.setAttribute("data-hover-focus-lock", status)
  for (const node of document.getElementsByClassName("hover-focus-lock-value")) {
    node.textContent = LOCK_LABELS[status]
  }
}

const resolveScope = (element: Element | null): HTMLElement | null => {
  if (!(element instanceof HTMLElement)) {
    return null
  }
  return element.closest(HOVER_SCOPE_SELECTOR) as HTMLElement | null
}

const resolveBlock = (element: Element | null): HTMLElement | null => {
  if (!(element instanceof HTMLElement)) {
    return null
  }
  return element.closest(".hover-focus-block") as HTMLElement | null
}

const clearRenderedFocus = () => {
  const scope = hoverFocusState.activeScope
  if (scope) {
    scope.classList.remove("is-hover-focus-engaged")
    for (const unit of scope.querySelectorAll(HOVER_UNIT_SELECTOR)) {
      unit.classList.remove("is-active", "is-dimmed", "is-locked")
    }
    for (const block of scope.querySelectorAll(".hover-focus-block")) {
      block.classList.remove("is-hover-focus-block-active", "is-hover-focus-block-dimmed")
    }
  }

  hoverFocusState.activeUnit = null
  hoverFocusState.activeScope = null
  hoverFocusState.activeBlock = null
}

const clearFocus = (resetLock = true) => {
  clearRenderedFocus()
  if (resetLock) {
    hoverFocusState.lockedUnit = null
  }
  updateLockStatus()
}

const renderFocusedUnit = (unit: HTMLElement, lockUnit = false) => {
  const scope = resolveScope(unit)
  if (!scope) {
    return
  }

  const block = resolveBlock(unit)
  clearRenderedFocus()

  scope.classList.add("is-hover-focus-engaged")
  for (const scopeUnit of scope.querySelectorAll(HOVER_UNIT_SELECTOR)) {
    if (scopeUnit === unit) {
      scopeUnit.classList.add("is-active")
      scopeUnit.classList.remove("is-dimmed")
    } else {
      scopeUnit.classList.remove("is-active", "is-locked")
      scopeUnit.classList.add("is-dimmed")
    }
  }

  for (const scopeBlock of scope.querySelectorAll(".hover-focus-block")) {
    if (scopeBlock === block) {
      scopeBlock.classList.add("is-hover-focus-block-active")
      scopeBlock.classList.remove("is-hover-focus-block-dimmed")
    } else {
      scopeBlock.classList.remove("is-hover-focus-block-active")
      scopeBlock.classList.add("is-hover-focus-block-dimmed")
    }
  }

  if (lockUnit) {
    hoverFocusState.lockedUnit = unit
    unit.classList.add("is-locked")
  } else {
    unit.classList.remove("is-locked")
  }

  hoverFocusState.activeUnit = unit
  hoverFocusState.activeScope = scope
  hoverFocusState.activeBlock = block
  updateLockStatus()
}

const activateUnit = (unit: HTMLElement, options: { lock?: boolean } = {}) => {
  if (resolveMode() !== "on") {
    return
  }
  const shouldLock = options.lock === true
  if (hoverFocusState.lockedUnit && !shouldLock && hoverFocusState.lockedUnit !== unit) {
    return
  }
  renderFocusedUnit(unit, shouldLock || hoverFocusState.lockedUnit === unit)
}

const applyHoverFocusState = (mode: string, color: string) => {
  const resolvedMode = mode === "on" ? "on" : DEFAULT_MODE
  const resolvedColor = COLOR_LABELS[color] ? color : DEFAULT_COLOR
  document.documentElement.setAttribute("data-hover-focus", resolvedMode)
  document.documentElement.setAttribute("data-hover-focus-color", resolvedColor)
  saveStoredValue(HOVER_FOCUS_MODE_KEY, resolvedMode)
  saveStoredValue(HOVER_FOCUS_COLOR_KEY, resolvedColor)

  for (const node of document.getElementsByClassName("hover-focus-state-value")) {
    node.textContent = MODE_LABELS[resolvedMode]
  }
  for (const node of document.getElementsByClassName("hover-focus-color-value")) {
    node.textContent = COLOR_LABELS[resolvedColor]
  }

  for (const button of document.querySelectorAll(".hover-focus-toggle")) {
    const element = button as HTMLButtonElement
    const isActive = element.dataset.hoverFocusValue === resolvedMode
    element.classList.toggle("is-active", isActive)
    element.setAttribute("aria-pressed", isActive ? "true" : "false")
  }

  for (const button of document.querySelectorAll(".hover-focus-color")) {
    const element = button as HTMLButtonElement
    const isActive = element.dataset.hoverFocusColor === resolvedColor
    element.classList.toggle("is-active", isActive)
    element.setAttribute("aria-pressed", isActive ? "true" : "false")
  }

  if (resolvedMode !== "on") {
    clearFocus(true)
  } else if (hoverFocusState.lockedUnit) {
    renderFocusedUnit(hoverFocusState.lockedUnit, true)
  } else {
    updateLockStatus()
  }
}

const setupHoverFocus = () => {
  const mode = readStoredValue(HOVER_FOCUS_MODE_KEY, DEFAULT_MODE)
  const color = readStoredValue(HOVER_FOCUS_COLOR_KEY, DEFAULT_COLOR)

  const scopes = [...document.querySelectorAll("[data-hover-focus-scope]")]
  scopes.forEach((scope) => decorateHoverScope(scope))
  applyHoverFocusState(mode, color)

  for (const button of document.querySelectorAll(".hover-focus-toggle")) {
    const element = button as HTMLButtonElement
    if (element.dataset.hoverFocusBound === "true") {
      continue
    }
    const onClick = () => {
      applyHoverFocusState(element.dataset.hoverFocusValue ?? DEFAULT_MODE, readStoredValue(HOVER_FOCUS_COLOR_KEY, DEFAULT_COLOR))
    }
    element.dataset.hoverFocusBound = "true"
    element.addEventListener("click", onClick)
    registerHoverFocusCleanup(() => element.removeEventListener("click", onClick))
  }

  for (const button of document.querySelectorAll(".hover-focus-color")) {
    const element = button as HTMLButtonElement
    if (element.dataset.hoverFocusBound === "true") {
      continue
    }
    const onClick = () => {
      applyHoverFocusState(readStoredValue(HOVER_FOCUS_MODE_KEY, DEFAULT_MODE), element.dataset.hoverFocusColor ?? DEFAULT_COLOR)
    }
    element.dataset.hoverFocusBound = "true"
    element.addEventListener("click", onClick)
    registerHoverFocusCleanup(() => element.removeEventListener("click", onClick))
  }

  const onPointerOver = (event: Event) => {
    if (resolveMode() !== "on" || hoverFocusState.lockedUnit) {
      return
    }
    const target = event.target instanceof Element ? event.target.closest(HOVER_UNIT_SELECTOR) : null
    if (!(target instanceof HTMLElement)) {
      return
    }
    activateUnit(target)
  }

  const onPointerOut = (event: Event) => {
    if (resolveMode() !== "on" || hoverFocusState.lockedUnit) {
      return
    }

    const target = event.target instanceof Element ? event.target.closest(HOVER_UNIT_SELECTOR) : null
    if (!(target instanceof HTMLElement)) {
      return
    }

    const related = event instanceof MouseEvent ? event.relatedTarget : null
    const nextTarget = related instanceof Element ? related.closest(HOVER_UNIT_SELECTOR) : null
    if (nextTarget) {
      return
    }

    clearFocus(false)
  }

  const onKeyDown = (event: KeyboardEvent) => {
    if (resolveMode() !== "on") {
      return
    }

    if (event.key === "Escape") {
      clearFocus(true)
      return
    }

    if (event.key !== "Alt") {
      return
    }

    const target = hoverFocusState.activeUnit
    if (!target || hoverFocusState.lockedUnit === target) {
      return
    }
    activateUnit(target, { lock: true })
  }

  if (document.body.dataset.hoverFocusEventsBound !== "true") {
    document.body.dataset.hoverFocusEventsBound = "true"
    document.addEventListener("pointerover", onPointerOver)
    document.addEventListener("pointerout", onPointerOut)
    document.addEventListener("keydown", onKeyDown)
    registerHoverFocusCleanup(() => {
      document.body.dataset.hoverFocusEventsBound = "false"
      document.removeEventListener("pointerover", onPointerOver)
      document.removeEventListener("pointerout", onPointerOut)
      document.removeEventListener("keydown", onKeyDown)
    })
  }
}

document.addEventListener("nav", setupHoverFocus)

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupHoverFocus, { once: true })
} else {
  setupHoverFocus()
}
