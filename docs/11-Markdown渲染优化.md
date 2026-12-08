# 智能体对话 Markdown 渲染优化

> 📌 **历史文档**：本文记录阶段性设计与迭代过程，部分技术方案已被后续架构取代。
> 当前架构与对外表述以 `AGENTS.md` 和 `32-项目介绍与选题.md` 为准。

> 日期：2026-11-05 · 状态：**已完成并验证通过**

---

## 1. 问题

智能体输出的是**标准 Markdown**（`**加粗**`、`| 表格 |`、`- 列表`、`# 标题`），
但前端用 `whitespace-pre-wrap` 直接吐纯文本，结果是：

```
| 课程 | 领域 | 知识点数 | 视频时长 |
|------|------|----------|----------|
| 《2.4.1 死锁的概念》 | 操作系统 | 8 个 | 17 分钟 |
```

**标记符号原样显示，完全没法读。** 而 LLM 天然爱用 Markdown 组织答案，
这个不渲染等于浪费了它一半的表达能力。

---

## 2. 方案

### 2.1 引入渲染库

```bash
npm install react-markdown remark-gfm
```

- `react-markdown`：React 生态标准，输出 React 元素而非 `dangerouslySetInnerHTML`（**天然防 XSS**）
- `remark-gfm`：支持表格、删除线等 GitHub 扩展语法，**中文场景必须**（智能体经常输出表格对比）

版本：`react-markdown@10.1.0`、`remark-gfm@4`。装完后构建体积 466KB（gzip 146KB）。

### 2.2 统一渲染组件

新增 `src/components/AssistantMarkdown.tsx`，两个入口共用：

```tsx
<AssistantMarkdown
  content={content}
  streaming={streaming}          // 流式时末尾显示光标
  citeIndexes={new Set(...)}     // 哪些 [n] 该渲染成角标
  onCitationClick={onSeek}       // 点击角标 → 跳转视频
  tone="assistant" | "user"      // 用户气泡反向配色
/>
```

### 2.3 关键实现点

**① 引用角标只能替换文本节点**

正文里的 `[1][2]` 要变成可点击 chip，但不能碰标签内部。因为 ReactMarkdown 生成的 children 可能是 `string | ReactNode[] | JSX`，需要对承载文本的组件（`p` / `li` / `strong` / `td` / `th`）做递归处理：

```tsx
const renderChildren = (children: ReactNode): ReactNode => {
  if (typeof children === "string") return splitCitations(children, known, onClick);
  if (Array.isArray(children)) {
    return children.map((child, i) => <span key={i}>{renderChildren(child)}</span>);
  }
  return children;   // 比如 <code> 这种，不处理
};
```

**② 只替换已知引用**

```tsx
const known = new Set(citations.map(c => c.idx));
// 正文出现 [1] 但当前没有引用 1 → 保持原文本，不误标
```

**③ 代码块区分行内与块级**

```tsx
if (!languageMatch && !text.includes("\n")) {
  return <code className="md-inline-code">{children}</code>;  // 行内
}
// 否则渲染成带语言标签 + 复制按钮的深色块
```

---

## 3. 样式设计

写在 `src/styles/index.css`，以 `.md-body` 为作用域，**不影响站点其他部分**。

### 3.1 排版原则：紧凑

气泡里不需要网页级的留白。默认 Markdown 的 `margin: 1em` 会让气泡臃肿，所以：

```css
.md-body { font-size: 0.875rem; line-height: 1.7; }
.md-body > * + * { margin-top: 0.6em; }   /* 而不是 1em */
.md-body p { margin: 0; }
```

**标题降级**：Markdown 的 `#` → `h1`（1.5rem 太大），统一mapping 到 `h2`/`h4`/`h5`，
只保留层级差异不加粗放大；`h2` 加一条下划线做分节。

### 3.2 表格：允许换行 + 最小宽度

第一版用了 `white-space: nowrap`，结果在 380px 宽的气泡里**文字被裁切**（截图里「资源不能被其他进」断掉了）。

修复：

```css
/* 允许单元格换行（关键） */
.md-body th, .md-body td {
  white-space: normal;
  word-break: break-word;
  min-width: 3.5em;        /* 多列表格不压成竖条 */
}
/* 极窄时外层横向滚动兜底 */
.md-body > table {
  display: block;
  overflow-x: auto;
}
```

实测：2 列表格在 706px 容器里 `scrollWidth === clientWidth`、**零裁切**；
4 列表格在 380px 气泡里会横向滚动（**比压缩到一行一个词更可读**）。

> 这里有个取舍：**窄容器里的宽表格，滑动比压缩好**。
> 压缩会让「有并等待」变成竖排四个字，滑动至少保持可读性。

### 3.3 用户气泡反向配色

用户消息也是 Markdown 渲染（学生可能贴代码或列表），但背景是蓝底白字，
需要 `.md-body-user` 单独配色：

```css
.md-body-user .md-inline-code { background: rgba(255,255,255,.18); color: #fff; }
.md-body-user .md-cite { border-color: rgba(255,255,255,.35); }
.md-body-user table th { background: rgba(255,255,255,.15); }
```

### 3.4 引用 chip

```css
.md-cite {
  vertical-align: super;      /* 上标 */
  font-size: 0.72em;
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #2563eb;
}
.md-cite:hover { background: #2563eb; color: #fff; }
```

---

## 4. 接入位置

| 文件 | 改动 |
|---|---|
| `components/AssistantMarkdown.tsx` | **新增**统一渲染组件 |
| `styles/index.css` | 新增 `.md-body` 系列样式（约 220 行） |
| `components/CourseAIAssistant.tsx` | 用户/助手气泡改用 `AssistantMarkdown`，加引用角标联动 |
| `pages/AssistantPage.tsx` | 同上（无引用角标，总智能体不注入节点引用） |
| `package.json` | 加 `react-markdown`、`remark-gfm` |

---

## 5. 验证结果

`demo/verify_markdown.py`（Playwright 真实浏览器，检查 DOM 结构而非只看截图）：

### 5.1 课程助手（播放页）

```
渲染检查: {'found': True, 'count': 2, 'strong': 10, 'li': 3,
           'table': 1, 'userBubble': True, 'hasRawStars': False}
  ✓ 有 .md-body 容器
  ✓ 用户气泡也走了 Markdown
  ✓ 加粗生效（10 个 <strong>）
  ✓ 列表生效（3 个 <li>）
  ✓ ** 原始标记已消失
  ✓ 表格渲染（1 个 <table>）
控制台错误: 0
```

### 5.2 总智能体页（/assistant）

```
渲染检查: {'found': True, 'table': 1, 'thead': 1,
           'hasRawStars': False, 'hasRawPipes': False}
  ✓ 表格生效（含 <thead>）
  ✓ | 原始竖线已消失
```

### 5.3 表格裁切专项检查

```
{ "hasTable": true, "containerWidth": 706, "tableWidth": 706,
  "scrollWidth": 706, "needsScroll": false, "truncatedCells": 0 }
```

**零裁切**。

---

## 6. 效果对比

**修复前**：

```
| 课程 | 领域 | 知识点数 | 视频时长 |
|------|------|----------|----------|
| 《2.4.1 死锁的概念》 | 操作系统 | 8 个 | 17 分钟 |
需要我帮你查看某门课的大纲吗？
```

**修复后**：真正的表格（表头灰底、斑马纹、边框），加粗是加粗，列表是圆点对齐。

---

## 7. 踩的坑

### 7.1 验证脚本选错了元素

第一次验证总智能体页显示 `strong: 0 / li: 0`，以为渲染失败。实际是
`document.querySelector('.md-body')` 取到了**用户气泡**（它也是 `.md-body`，只是多了 `.md-body-user`）。

修复：排除 `.md-body-user` 后取最后一个。

> 教训：**验证要断言 DOM 结构，也要选对元素**。只看「有没有 .md-body」会漏掉「渲染成空壳」的情况。

### 7.2 `:has()` 选择器不保险

一开始想用 `table:not(:has(th:nth-child(3)))` 区分 2 列/多列表格，
但 `:has()` 在部分环境不支持。改成统一 `min-width: 3.5em`，实测 2 列表格也不受影响。

### 7.3 表格从 nowrap 改 normal 引发的新问题

`nowrap` → `normal` 解决了裁切，但 4 列表格在 380px 气泡里变成「一行一个词」。
最终方案是 `min-width + overflow-x`：**允许滑动，而不是强行压缩**。

---

## 8. 未做的

| 项 | 说明 |
|---|---|
| 代码语法高亮 | 需要 `rehype-highlight` + 主题 CSS，目前代码块是单色。演示场景代码很少，暂未加 |
| 图片渲染 | 智能体目前不输出图片 |
| 数学公式 | 需要 `remark-math` + `katex`。课程里有「≤」这类符号但不复杂，暂未加 |

如果后续智能体开始输出公式（如复杂度分析 `O(n²)`）或代码示例增多，这两项值得补。
