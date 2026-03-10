// @ts-ignore
import hoverFocusScript from "./scripts/hoverFocus.inline"
import styles from "./styles/hoverFocusControls.scss"
import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import { classNames } from "../util/lang"

const HOVER_COLORS = [
  { id: "sand", label: "柔沙", note: "暖纸感，最接近报纸底色" },
  { id: "sage", label: "薄荷", note: "更冷静，适合长文" },
  { id: "rose", label: "玫瑰", note: "稍有人文强调，不刺眼" },
  { id: "sky", label: "天青", note: "边界更清楚，导向感更强" },
] as const

const HoverFocusControls: QuartzComponent = ({ displayClass }: QuartzComponentProps) => {
  return (
    <section class={classNames(displayClass, "hover-focus-controls")}>
      <div class="hover-focus-head">
        <p class="hover-focus-kicker">Hover Focus</p>
        <p class="hover-focus-current">
          当前 <strong class="hover-focus-state-value">关闭</strong>
        </p>
      </div>
      <p class="hover-focus-note">句子级悬停高亮。长句会按停顿轻微拆分，颜色柔和，字会轻微放大。</p>

      <div class="hover-focus-toggle-row" role="group" aria-label="Hover focus mode">
        <button type="button" class="hover-focus-toggle" data-hover-focus-value="on">
          开启
        </button>
        <button type="button" class="hover-focus-toggle" data-hover-focus-value="off">
          关闭
        </button>
      </div>

      <div class="hover-focus-status-row">
        <p class="hover-focus-current">
          锁定 <strong class="hover-focus-lock-value">未锁定</strong>
        </p>
        <p class="hover-focus-shortcut">Alt/Option 锁定，Esc 解除</p>
      </div>

      <div class="hover-focus-palette-head">
        <p class="hover-focus-kicker">Highlight Color</p>
        <p class="hover-focus-current">
          当前色 <strong class="hover-focus-color-value">柔沙</strong>
        </p>
      </div>
      <div class="hover-focus-palette" role="group" aria-label="Hover highlight color">
        {HOVER_COLORS.map((color) => (
          <button
            key={color.id}
            type="button"
            class="hover-focus-color"
            data-hover-focus-color={color.id}
            data-hover-focus-label={color.label}
            title={color.note}
          >
            <span class={`hover-focus-swatch hover-focus-swatch-${color.id}`} aria-hidden="true"></span>
            <span class="hover-focus-color-copy">
              <strong>{color.label}</strong>
              <span>{color.note}</span>
            </span>
          </button>
        ))}
      </div>
    </section>
  )
}

HoverFocusControls.beforeDOMLoaded = hoverFocusScript
HoverFocusControls.afterDOMLoaded = hoverFocusScript
HoverFocusControls.css = styles

export default (() => HoverFocusControls) satisfies QuartzComponentConstructor
