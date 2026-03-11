type TermLensEntry = {
  id: string
  label: string
  aliases: string[]
  definition: string
}

type TermLensMatch = {
  start: number
  end: number
  text: string
  entry: TermLensEntry
}

const TERM_LENS_SCOPE_SELECTOR = ".article-body-copy"
const TERM_LENS_PANEL_SELECTOR = "[data-term-lens-panel]"
const TERM_LENS_TARGET_SELECTOR = "p, li, blockquote, h2, h3, h4"
const TERM_LENS_SKIP_SELECTOR = [
  ".term-lens-term",
  "a",
  "code",
  "pre",
  "kbd",
  "samp",
  "script",
  "style",
  ".katex",
]

const TERM_LENS_ENTRIES: TermLensEntry[] = [
  {
    id: "reinforcement-learning",
    label: "强化学习 / RL",
    aliases: ["强化学习", "Reinforcement Learning", "RL"],
    definition: "一种通过奖励信号来学习决策策略的框架，重点是让智能体在试错中学会长期回报更高的行为。",
  },
  {
    id: "policy-gradient",
    label: "策略梯度",
    aliases: ["策略梯度", "Policy Gradient", "policy gradient"],
    definition: "直接优化策略参数的方法，用梯度上升让动作分布朝着更高回报的方向移动。",
  },
  {
    id: "ppo",
    label: "PPO",
    aliases: ["PPO", "Proximal Policy Optimization"],
    definition: "一种常用的策略梯度算法，通过限制每次策略更新的幅度来提高训练稳定性。",
  },
  {
    id: "llm",
    label: "大语言模型 / LLM",
    aliases: ["大语言模型", "LLM", "Large Language Model"],
    definition: "用大规模文本训练得到的生成模型，擅长理解和生成自然语言。",
  },
  {
    id: "trajectory-planning",
    label: "轨迹规划",
    aliases: ["轨迹规划", "trajectory planning", "Trajectory Planning"],
    definition: "在约束条件下生成一条可执行运动轨迹的问题，通常要同时考虑安全性、平滑性和代价。",
  },
  {
    id: "reference-trajectory",
    label: "参考轨迹",
    aliases: ["参考轨迹", "reference trajectory", "Reference Trajectory"],
    definition: "供控制器或下游模块跟踪的目标轨迹，强调可执行和可跟踪，而不仅是几何路径。",
  },
  {
    id: "cross-medium",
    label: "跨介质",
    aliases: ["跨介质", "cross-medium", "Cross-medium"],
    definition: "运动主体需要穿越不同物理介质的情形，通常意味着动力学、阻力和约束会在切换处突变。",
  },
  {
    id: "uaav",
    label: "UAAV",
    aliases: ["UAAV", "跨介质无人机", "水空跨介质无人机"],
    definition: "能够在空气与水等不同介质中运动的无人平台，设计重点通常在介质切换与统一规划。",
  },
  {
    id: "minco",
    label: "MINCO",
    aliases: ["MINCO"],
    definition: "一类面向最小控制代价或高阶平滑约束的轨迹参数化方法，适合做连续、可优化的轨迹表示。",
  },
  {
    id: "bspline",
    label: "B-spline",
    aliases: ["B-spline", "B spline", "样条"],
    definition: "一种局部可控、平滑性好的曲线表示方式，常用于轨迹生成与几何拟合。",
  },
  {
    id: "rrt",
    label: "RRT",
    aliases: ["RRT", "Rapidly-exploring Random Tree"],
    definition: "一种基于随机扩展的采样规划方法，适合在复杂空间中快速找到可行路径。",
  },
  {
    id: "mpc",
    label: "MPC",
    aliases: ["MPC", "Model Predictive Control"],
    definition: "通过滚动优化未来一段时间内的控制输入来做决策的方法，强调实时性与约束处理。",
  },
  {
    id: "nonconvex",
    label: "非凸",
    aliases: ["非凸", "non-convex", "nonconvex"],
    definition: "目标或约束不满足凸性时，优化问题可能出现多个局部最优，求解难度通常会明显上升。",
  },
  {
    id: "convex",
    label: "凸",
    aliases: ["凸", "convex"],
    definition: "满足凸性时，局部最优通常也是全局最优，因此优化更稳定、分析也更清楚。",
  },
  {
    id: "manifold",
    label: "流形",
    aliases: ["流形", "manifold", "Manifold"],
    definition: "一种局部近似欧氏空间、但整体可能弯曲的几何结构，常用来描述受约束的状态集合。",
  },
  {
    id: "state-space",
    label: "状态空间",
    aliases: ["状态空间", "state space", "State Space"],
    definition: "系统所有可能状态组成的空间，规划和控制问题通常都在这个空间里描述可行性与演化。",
  },
  {
    id: "feasible-set",
    label: "可行域",
    aliases: ["可行域", "feasible set", "feasibility region"],
    definition: "满足全部约束的解集合，任何有效轨迹或参数都必须落在这个区域内。",
  },
  {
    id: "interface",
    label: "界面",
    aliases: ["界面", "interface"],
    definition: "这里指不同介质或不同区域的边界面，跨越它时往往会引入额外的动力学和约束变化。",
  },
  {
    id: "switch-point",
    label: "切换点",
    aliases: ["切换点", "switch point", "switching point"],
    definition: "系统从一种模式或介质切换到另一种模式的位置或时刻，通常是全局规划里最难的一类变量。",
  },
  {
    id: "obstacle",
    label: "障碍物",
    aliases: ["障碍物", "obstacle", "Obstacle"],
    definition: "在规划中需要避开的空间区域，它既影响可行域，也影响代价和搜索难度。",
  },
]

const termLensAsciiAliasPattern = /^[A-Za-z0-9.+#/-]+(?:\s+[A-Za-z0-9.+#/-]+)*$/

const registerTermLensCleanup = (fn: () => void) => {
  if (typeof window.addCleanup === "function") {
    window.addCleanup(fn)
  }
}

const escapeTermLensRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")

const buildTermLensRegex = (alias: string) => {
  const escaped = escapeTermLensRegExp(alias)
  if (termLensAsciiAliasPattern.test(alias)) {
    return new RegExp(`(^|[^A-Za-z0-9])(${escaped})(?=$|[^A-Za-z0-9])`, "gi")
  }
  return new RegExp(escaped, "g")
}

const termLensPatterns = TERM_LENS_ENTRIES.flatMap((entry) =>
  entry.aliases.map((alias) => ({
    entry,
    alias,
    regex: buildTermLensRegex(alias),
    ascii: termLensAsciiAliasPattern.test(alias),
  })),
).sort((left, right) => right.alias.length - left.alias.length)

const shouldSkipTermLensNode = (node: Text): boolean => {
  const parent = node.parentElement
  if (!parent) {
    return true
  }

  return TERM_LENS_SKIP_SELECTOR.some((selector) => parent.closest(selector) !== null)
}

const collectTermLensMatches = (text: string): TermLensMatch[] => {
  const matches: TermLensMatch[] = []

  for (const pattern of termLensPatterns) {
    pattern.regex.lastIndex = 0
    let match = pattern.regex.exec(text)
    while (match) {
      const offset = pattern.ascii ? (match[1]?.length ?? 0) : 0
      const value = pattern.ascii ? match[2] : match[0]
      if (value) {
        const start = match.index + offset
        matches.push({
          start,
          end: start + value.length,
          text: value,
          entry: pattern.entry,
        })
      }

      if (pattern.regex.lastIndex === match.index) {
        pattern.regex.lastIndex += 1
      }
      match = pattern.regex.exec(text)
    }
  }

  matches.sort((left, right) => {
    if (left.start !== right.start) {
      return left.start - right.start
    }
    return right.end - left.end
  })

  const filtered: TermLensMatch[] = []
  let currentEnd = -1
  for (const match of matches) {
    if (match.start < currentEnd) {
      continue
    }
    filtered.push(match)
    currentEnd = match.end
  }

  return filtered
}

const wrapTermLensNode = (node: Text) => {
  const rawText = node.textContent ?? ""
  if (!rawText.trim()) {
    return
  }

  const matches = collectTermLensMatches(rawText)
  if (matches.length === 0) {
    return
  }

  const fragment = document.createDocumentFragment()
  let cursor = 0

  for (const match of matches) {
    if (match.start > cursor) {
      fragment.appendChild(document.createTextNode(rawText.slice(cursor, match.start)))
    }

    const span = document.createElement("span")
    span.className = "term-lens-term"
    span.textContent = rawText.slice(match.start, match.end)
    span.tabIndex = 0
    span.dataset.termId = match.entry.id
    span.dataset.termLabel = match.entry.label
    span.dataset.termDefinition = match.entry.definition
    span.setAttribute("aria-label", `${match.text}: ${match.entry.definition}`)
    fragment.appendChild(span)
    cursor = match.end
  }

  if (cursor < rawText.length) {
    fragment.appendChild(document.createTextNode(rawText.slice(cursor)))
  }

  node.replaceWith(fragment)
}

const decorateTermLensScope = (scope: HTMLElement) => {
  const targets = [...scope.querySelectorAll(TERM_LENS_TARGET_SELECTOR)] as HTMLElement[]
  targets.forEach((target) => {
    if (target.dataset.termLensDecorated === "true") {
      return
    }
    target.dataset.termLensDecorated = "true"

    const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT)
    const nodes: Text[] = []
    let currentNode = walker.nextNode()
    while (currentNode) {
      if (currentNode.nodeType === Node.TEXT_NODE && !shouldSkipTermLensNode(currentNode as Text)) {
        nodes.push(currentNode as Text)
      }
      currentNode = walker.nextNode()
    }

    nodes.forEach((node) => wrapTermLensNode(node))
  })
}

const updateTermLensPanel = (panel: HTMLElement, term: HTMLElement | null, detectedCount: number, examples: string[]) => {
  const title = panel.querySelector(".term-lens-title") as HTMLElement | null
  const definition = panel.querySelector(".term-lens-definition") as HTMLElement | null
  const note = panel.querySelector(".term-lens-note") as HTMLElement | null

  if (!title || !definition || !note) {
    return
  }

  if (!term) {
    title.textContent = "悬停术语"
    definition.textContent = "把鼠标停在正文里的术语上，这里会出现一句解释。"
    note.textContent =
      detectedCount > 0
        ? `已识别 ${detectedCount} 个术语，例如 ${examples.join("、")}。`
        : "当前这篇里还没有识别出常见术语。"
    return
  }

  title.textContent = term.textContent?.trim() || term.dataset.termLabel || "术语"
  definition.textContent = term.dataset.termDefinition || "这是一条术语解释。"
  note.textContent = term.dataset.termLabel || "研究术语"
}

const setupTermLens = () => {
  const article = document.querySelector(".newspaper-article") as HTMLElement | null
  const scope = article?.querySelector(TERM_LENS_SCOPE_SELECTOR) as HTMLElement | null
  const panel = article?.querySelector(TERM_LENS_PANEL_SELECTOR) as HTMLElement | null
  if (!article || !scope || !panel || article.dataset.termLensBound === "true") {
    return
  }
  article.dataset.termLensBound = "true"

  decorateTermLensScope(scope)

  const terms = [...scope.querySelectorAll(".term-lens-term")] as HTMLElement[]
  const uniqueLabels = Array.from(
    new Set(terms.map((term) => term.dataset.termLabel || term.textContent || "").filter(Boolean)),
  )
  const examples = uniqueLabels.slice(0, 4)
  updateTermLensPanel(panel, null, uniqueLabels.length, examples)

  let activeTerm: HTMLElement | null = null
  const setActiveTerm = (term: HTMLElement | null) => {
    if (activeTerm && activeTerm !== term) {
      activeTerm.classList.remove("is-active")
    }
    activeTerm = term
    if (activeTerm) {
      activeTerm.classList.add("is-active")
    }
    updateTermLensPanel(panel, term, uniqueLabels.length, examples)
  }

  const onPointerOver = (event: Event) => {
    const target = event.target instanceof Element ? event.target.closest(".term-lens-term") : null
    if (!(target instanceof HTMLElement)) {
      return
    }
    setActiveTerm(target)
  }

  const onFocusIn = (event: FocusEvent) => {
    const target = event.target instanceof Element ? event.target.closest(".term-lens-term") : null
    if (!(target instanceof HTMLElement)) {
      return
    }
    setActiveTerm(target)
  }

  const onPointerLeave = () => {
    if (activeTerm) {
      activeTerm.classList.remove("is-active")
    }
    activeTerm = null
  }

  scope.addEventListener("pointerover", onPointerOver)
  scope.addEventListener("focusin", onFocusIn)
  scope.addEventListener("pointerleave", onPointerLeave)
  registerTermLensCleanup(() => {
    scope.removeEventListener("pointerover", onPointerOver)
    scope.removeEventListener("focusin", onFocusIn)
    scope.removeEventListener("pointerleave", onPointerLeave)
    delete article.dataset.termLensBound
  })
}

document.addEventListener("nav", setupTermLens)

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupTermLens, { once: true })
} else {
  setupTermLens()
}
