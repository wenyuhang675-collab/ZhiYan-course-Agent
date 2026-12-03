# 知言 Agent · 前端

React 18 + Vite 5 + TypeScript + Tailwind 3，消费后端 SSE 事件流。

## 开发

```powershell
cd D:\rag\Zhiyan-Agent\frontend
npm install          # 首次
npm run dev          # http://127.0.0.1:5173
npm run build        # 类型检查 + 生产构建
```

`vite.config.ts` 里已配置 `proxy`：`/api` → `http://127.0.0.1:8000`，所以前端不需要处理跨域。

## 目录

```
src/
  main.tsx              入口
  App.tsx               三栏布局 + 状态编排
  types.ts              与后端共享的类型定义
  api.ts                REST 封装 + SSE 流解析
  index.css             Tailwind + 基础样式
  components/
    SessionSidebar.tsx  会话列表、新建/删除、记忆卡片
    ChatPanel.tsx       对话区外壳
    ContextBar.tsx      课程/模型/检索状态
    MessageList.tsx     消息列表 + 空态
    AssistantMessage.tsx Markdown 渲染 + 引用角标
    ToolCallCard.tsx    工具调用折叠卡片
    Composer.tsx        输入框
    CitationPanel.tsx   引用侧栏
```

## SSE 事件契约

后端 `POST /api/chat/stream` 返回 `text/event-stream`，事件类型见 `src/types.ts` 顶部注释。
