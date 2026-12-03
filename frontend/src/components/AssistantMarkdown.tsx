import { useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface Props {
  content: string;
  /** 引用索引集合：正文里的 [n] 若命中则渲染成可点击角标 */
  citeIndexes?: Set<number>;
  onCitationClick?: (idx: number) => void;
  /** 流式输出中：末尾显示光标 */
  streaming?: boolean;
  /** 气泡配色（用户消息用白色文字） */
  tone?: "assistant" | "user";
}

/**
 * 统一的 Markdown 渲染组件。
 *
 * 解决两个问题：
 *  1. 智能体输出的是标准 Markdown（**加粗**、`代码`、| 表格 |、- 列表…），
 *     直接 whitespace-pre-wrap 会把标记原样吐出来，很难读。
 *  2. 正文里的 [1][2] 引用角标需要变成可点击的 chip，与右侧引用列表联动。
 *
 * 实现要点：引用角标只能在**文本节点**里替换（不能碰标签内部），
 * 所以对 p / li / strong 等承载文本的组件做 children 递归处理。
 */
const AssistantMarkdown = ({
  content,
  citeIndexes,
  onCitationClick,
  streaming = false,
  tone = "assistant"
}: Props) => {
  const renderChildren = (children: ReactNode): ReactNode => {
    if (!citeIndexes || !onCitationClick) return children;
    if (typeof children === "string") {
      return splitCitations(children, citeIndexes, onCitationClick);
    }
    if (Array.isArray(children)) {
      return children.map((child, i) => <span key={i}>{renderChildren(child)}</span>);
    }
    return children;
  };

  const wrapText = (children: ReactNode) =>
    citeIndexes && onCitationClick ? renderChildren(children) : children;

  return (
    <div className={`md-body ${tone === "user" ? "md-body-user" : ""}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p>{wrapText(children)}</p>,
          li: ({ children }) => <li>{wrapText(children)}</li>,
          strong: ({ children }) => <strong>{wrapText(children)}</strong>,
          em: ({ children }) => <em>{wrapText(children)}</em>,
          td: ({ children }) => <td>{wrapText(children)}</td>,
          th: ({ children }) => <th>{wrapText(children)}</th>,
          h1: ({ children }) => <h2>{wrapText(children)}</h2>,
          h3: ({ children }) => <h4>{wrapText(children)}</h4>,
          h4: ({ children }) => <h5>{wrapText(children)}</h5>,
          code: CodeBlock,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          )
        }}
      >
        {content}
      </ReactMarkdown>
      {streaming && <span className="md-cursor">▊</span>}
    </div>
  );
};

/** 代码块：带语言标签与复制按钮；行内代码走另一套样式 */
function CodeBlock(props: { className?: string; children?: ReactNode }) {
  const { className, children } = props;
  const match = /language-(\w+)/.exec(className || "");
  const text = String(children ?? "").replace(/\n$/, "");
  const [copied, setCopied] = useState(false);

  // 行内代码（没有 language- class 且内容很短不含换行）
  if (!match && !text.includes("\n")) {
    return <code className="md-inline-code">{children}</code>;
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* 剪贴板不可用时忽略 */
    }
  };

  return (
    <div className="md-code">
      <div className="md-code-head">
        <span>{match ? match[1] : "text"}</span>
        <button onClick={() => void copy()} type="button">
          {copied ? "已复制" : "复制"}
        </button>
      </div>
      <pre>
        <code>{text}</code>
      </pre>
    </div>
  );
}

/** 把 "分块有硬约束[1][2]" 里的角标切成可点击节点 */
function splitCitations(
  text: string,
  known: Set<number>,
  onClick: (idx: number) => void
): ReactNode {
  const parts: ReactNode[] = [];
  const re = /\[(\d{1,2})\]/g;
  let last = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = re.exec(text)) !== null) {
    const idx = Number(match[1]);
    if (!known.has(idx)) continue;
    if (match.index > last) parts.push(text.slice(last, match.index));
    parts.push(
      <button
        key={`c${key++}`}
        type="button"
        className="md-cite"
        onClick={() => onClick(idx)}
        title={`查看引用 ${idx}`}
      >
        {idx}
      </button>
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts.length > 0 ? parts : text;
}

export default AssistantMarkdown;
