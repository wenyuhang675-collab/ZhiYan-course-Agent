/** @type {import('tailwindcss').Config} */

/**
 * 设计令牌映射（依据 docs/31-前端优化设计规范.md §2）。
 *
 * 颜色全部指向 src/styles/index.css 里的 CSS 变量，组件里只写语义类名
 * （bg-card / text-muted-foreground / border-border / bg-destructive/5…）。
 *
 * 注意：变量是「RGB 通道三元组」形式（--color-accent-rgb: 37 99 235），
 * 用 rgb(var(--x) / <alpha-value>) 包裹后，Tailwind 的 /30 透明度语法才生效。
 * 若直接写成 var(--color-accent) 并指向十六进制色，
 * bg-accent/30 会**静默不生成任何 CSS**，很难在开发时察觉。
 */
const token = (name) => `rgb(var(--color-${name}-rgb) / <alpha-value>)`;

module.exports = {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: token("primary"), foreground: token("on-primary") },
        secondary: { DEFAULT: token("secondary"), foreground: token("on-secondary") },
        accent: {
          DEFAULT: token("accent"),
          foreground: token("on-accent"),
          hover: token("accent-hover"),
          soft: token("accent-soft")
        },
        background: token("background"),
        foreground: token("foreground"),
        card: { DEFAULT: token("card"), foreground: token("card-foreground") },
        muted: { DEFAULT: token("muted"), foreground: token("muted-foreground") },
        border: token("border"),
        destructive: { DEFAULT: token("destructive"), foreground: token("on-destructive") },
        success: { DEFAULT: token("success"), soft: token("success-soft") },
        warning: { DEFAULT: token("warning"), soft: token("warning-soft") },
        info: token("info"),
        ring: token("ring"),
        // 兼容别名：旧代码里的 brand 统一指向强调色，新代码请用 accent。
        brand: {
          DEFAULT: token("accent"),
          dark: token("accent-hover"),
          light: token("accent-soft")
        }
      },
      fontFamily: {
        sans: [
          "-apple-system",
          '"PingFang SC"',
          '"Microsoft YaHei"',
          '"Helvetica Neue"',
          "system-ui",
          "sans-serif"
        ]
      },
      boxShadow: {
        soft: "0 1px 2px rgba(15, 23, 42, 0.04), 0 8px 24px rgba(15, 23, 42, 0.06)",
        lift: "0 4px 8px rgba(15, 23, 42, 0.06), 0 16px 32px rgba(15, 23, 42, 0.10)"
      },
      transitionTimingFunction: { out: "var(--ease-out)", "in-out": "var(--ease-in-out)" },
      transitionDuration: {
        fast: "var(--duration-fast)",
        base: "var(--duration-base)",
        slow: "var(--duration-slow)"
      }
    }
  },
  plugins: []
};