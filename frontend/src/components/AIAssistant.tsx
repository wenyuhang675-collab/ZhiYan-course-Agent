import { useState, useEffect, useRef } from "react";

interface Message {
  role: "user" | "assistant";
  content: string;
  isAutoSummary?: boolean;
}

interface Note {
  id: string;
  content: string;
  timestamp: Date;
  videoProgress?: number;
}

interface CourseInfo {
  title: string;
  teacher: string;
  description: string;
}

interface AIAssistantProps {
  courseInfo?: CourseInfo;
  videoProgress?: number;
  totalDuration?: number;
  onVideoStart?: boolean;
}

const AIAssistant = ({ courseInfo, videoProgress = 0, totalDuration = 0, onVideoStart = false }: AIAssistantProps) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: courseInfo
        ? `你好！我是你的 AI 学习助手。当前课程是《${courseInfo.title}》，由 ${courseInfo.teacher} 老师讲授。我会跟随视频进度为你总结关键内容，你可以随时向我提问。准备好了吗？让我们开始学习吧！`
        : "你好！我是 AI 学习助手。你可以向我提问关于学习内容的问题，我会尽力帮助你解答。有什么不懂的地方吗？"
    }
  ]);
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [notes, setNotes] = useState<Note[]>([]);
  const [showNotes, setShowNotes] = useState(false);
  const [noteInput, setNoteInput] = useState("");
  const [displayedContent, setDisplayedContent] = useState("");
  const [pendingSummary, setPendingSummary] = useState<string | null>(null);
  const [lastSummaryMilestone, setLastSummaryMilestone] = useState(0);
  const [hasShownIntro, setHasShownIntro] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [displayedContent]);

  useEffect(() => {
    const lastMessage = messages[messages.length - 1];
    if (lastMessage && lastMessage.role === "assistant" && !isLoading) {
      setDisplayedContent(lastMessage.content);
    }
  }, [messages, isLoading]);

  const generateCourseIntro = async () => {
    if (!courseInfo || hasShownIntro) return;

    setHasShownIntro(true);
    setIsLoading(true);

    const introPrompt = `请为即将学习的课程生成一个课程介绍，格式如下：

📚 课程：《课程名称》
👨‍🏫 教师：教师名
📝 课程简介：简要描述

在学习过程中，我会：
• 在 25%、50%、75%、100% 进度时为你自动总结
• 随时解答你的问题
• 帮助你整理笔记

⏺️ 提示：点击右上角「📝 笔记」按钮可以随时记录学习内容，这些笔记会保存下来方便复习哦！

准备好了吗？让我们开始学习！`;

    try {
      const contextMessage = `\n\n【当前课程信息】\n课程名称：${courseInfo.title}\n授课教师：${courseInfo.teacher}\n课程描述：${courseInfo.description || "暂无描述"}\n\n请生成一段欢迎词和课程介绍，帮助学生了解即将学习的内容，并提醒他们可以使用笔记功能。`;

      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          messages: [
            { role: "assistant", content: "你是一个热情的AI学习助手，擅长引导和鼓励学生。" },
            { role: "user", content: introPrompt + contextMessage }
          ]
        })
      });

      const data = await response.json();

      if (data.success) {
        const introMessage: Message = {
          role: "assistant",
          content: data.content,
          isAutoSummary: true
        };
        setMessages(prev => [...prev, introMessage]);
      }
    } catch (error) {
      console.error("生成课程介绍失败:", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (onVideoStart && !hasShownIntro && courseInfo) {
      generateCourseIntro();
    }
  }, [onVideoStart, hasShownIntro, courseInfo]);

  const generateSummaryForProgress = async (progress: number, duration: number) => {
    if (!courseInfo || duration <= 0) return;

    const currentTime = progress * duration;
    const progressPercent = Math.round(progress * 100);

    let stageDescription = "";
    if (progressPercent < 25) {
      stageDescription = "课程开始阶段";
    } else if (progressPercent < 50) {
      stageDescription = "课程四分之一阶段";
    } else if (progressPercent < 75) {
      stageDescription = "课程中段";
    } else {
      stageDescription = "课程尾声";
    }

    const summaryPrompt = `${stageDescription}（${progressPercent}%）

当前进度：${Math.round(currentTime / 60)}分${Math.round(currentTime % 60)}秒 / ${Math.round(duration / 60)}分${Math.round(duration % 60)}秒

请根据当前视频进度，用简洁的语言总结这部分的主要内容和学习要点。用"📌"开头列出2-3个关键知识点。

格式示例：
📌 关键点1：...
📌 关键点2：...
📌 关键点3：...

是否保存为笔记？`;

    try {
      const contextMessage = `\n\n【当前课程信息】\n课程名称：${courseInfo.title}\n授课教师：${courseInfo.teacher}\n课程描述：${courseInfo.description || "暂无描述"}\n\n【当前任务】\n视频播放到${progressPercent}%，请根据当前进度生成阶段性总结。`;

      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          messages: [
            { role: "assistant", content: "你是一个AI学习助手，擅长总结课程内容。" },
            { role: "user", content: summaryPrompt + contextMessage }
          ]
        })
      });

      const data = await response.json();

      if (data.success) {
        const summaryMessage: Message = {
          role: "assistant",
          content: data.content,
          isAutoSummary: true
        };
        setMessages(prev => [...prev, summaryMessage]);
        setIsLoading(false);
      }
    } catch (error) {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!courseInfo || totalDuration <= 0) return;

    const milestones = [0.25, 0.5, 0.75, 1.0];
    
    for (const milestone of milestones) {
      if (videoProgress >= milestone && lastSummaryMilestone < milestone && !isLoading) {
        setLastSummaryMilestone(milestone);
        setIsLoading(true);
        generateSummaryForProgress(milestone, totalDuration);
        break;
      }
    }
  }, [videoProgress, totalDuration, courseInfo, isLoading]);

  const handleSend = async () => {
    if (!inputValue.trim() || isLoading) return;

    const userMessage: Message = { role: "user", content: inputValue };
    setMessages(prev => [...prev, userMessage]);
    setDisplayedContent("");
    setInputValue("");
    setIsLoading(true);

    try {
      let contextMessage = "";
      if (courseInfo) {
        const currentTime = videoProgress * totalDuration;
        contextMessage = `\n\n【当前课程信息】\n课程名称：${courseInfo.title}\n授课教师：${courseInfo.teacher}\n课程描述：${courseInfo.description || "暂无描述"}\n\n【当前视频进度】\n${Math.round(videoProgress * 100)}% (${Math.round(currentTime / 60)}分${Math.round(currentTime % 60)}秒 / ${Math.round(totalDuration / 60)}分${Math.round(totalDuration % 60)}秒)\n\n请根据以上课程信息和当前视频进度回答用户的问题。`;
      }

      const fullContent = inputValue + contextMessage;

      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          messages: [...messages, { role: "user", content: fullContent }].map(msg => ({
            role: msg.role,
            content: msg.content
          }))
        })
      });

      const data = await response.json();

      if (data.success) {
        const assistantMessage: Message = { role: "assistant", content: data.content };
        setMessages(prev => [...prev, assistantMessage]);
        
        let displayText = "";
        const fullResponse = data.content;
        for (let i = 0; i <= fullResponse.length; i++) {
          setTimeout(() => {
            setDisplayedContent(fullResponse.substring(0, i));
          }, i * 15);
        }
      } else {
        setMessages(prev => [...prev, { role: "assistant", content: "抱歉，发生了错误：" + data.error }]);
      }
    } catch (error) {
      setMessages(prev => [...prev, { role: "assistant", content: "网络错误，请稍后重试。" }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveSummaryAsNote = (summaryContent: string) => {
    const newNote: Note = {
      id: Date.now().toString(),
      content: summaryContent,
      timestamp: new Date(),
      videoProgress: Math.round(videoProgress * 100)
    };
    setNotes(prev => [...prev, newNote]);
    
    const confirmMessage: Message = {
      role: "assistant",
      content: `✅ 笔记已保存！\n\n已将这阶段的学习笔记保存到笔记列表中。随时可以在右侧查看和管理你的笔记。`
    };
    setMessages(prev => [...prev, confirmMessage]);
    setPendingSummary(null);
  };

  const handleIgnoreSummary = () => {
    setPendingSummary(null);
    setMessages(prev => [...prev, {
      role: "assistant",
      content: "好的，我会在下一个进度节点继续为你总结。继续学习吧！📚"
    }]);
  };

  const handleSaveNote = () => {
    if (!noteInput.trim()) return;

    const newNote: Note = {
      id: Date.now().toString(),
      content: noteInput,
      timestamp: new Date(),
      videoProgress: Math.round(videoProgress * 100)
    };

    setNotes(prev => [...prev, newNote]);
    setNoteInput("");
  };

  const handleDeleteNote = (noteId: string) => {
    setNotes(prev => prev.filter(note => note.id !== noteId));
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex h-full flex-col rounded-3xl bg-white shadow-lg border border-blue-100">
      <div className="flex items-center justify-between rounded-t-3xl border-b border-blue-100 bg-blue-500 p-4">
        <div>
          <h3 className="font-semibold text-white">🤖 AI 学习助手</h3>
          {courseInfo && (
            <p className="text-xs text-blue-100">
              {Math.round(videoProgress * 100)}% · {courseInfo.title}
            </p>
          )}
        </div>
        <button
          onClick={() => setShowNotes(!showNotes)}
          className="rounded-lg bg-blue-600 px-3 py-1 text-xs text-white hover:bg-blue-700 transition-colors"
        >
          📝 笔记 ({notes.length})
        </button>
      </div>

      {showNotes ? (
        <div className="flex-1 overflow-y-auto p-4">
          <div className="mb-4 space-y-3">
            <textarea
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              placeholder="记录课堂笔记..."
              className="w-full rounded-xl border border-blue-200 p-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 resize-none"
              rows={4}
            />
            <button
              onClick={handleSaveNote}
              className="w-full rounded-xl bg-blue-500 py-2 text-sm font-medium text-white hover:bg-blue-600 transition-colors"
            >
              保存笔记
            </button>
          </div>

          <div className="space-y-3">
            {notes.length === 0 && (
              <p className="text-center text-sm text-slate-500 py-8">暂无笔记</p>
            )}
            {notes.map((note) => (
              <div key={note.id} className="rounded-xl bg-blue-50 p-4 border border-blue-100">
                <div className="flex items-start justify-between">
                  <p className="flex-1 text-sm text-slate-700 whitespace-pre-wrap">{note.content}</p>
                  <button
                    onClick={() => handleDeleteNote(note.id)}
                    className="ml-2 text-slate-400 hover:text-red-500 transition-colors"
                  >
                    ✕
                  </button>
                </div>
                <div className="mt-2 flex items-center justify-between">
                  <p className="text-xs text-slate-400">
                    {note.timestamp.toLocaleString()}
                  </p>
                  {note.videoProgress !== undefined && (
                    <span className="text-xs text-blue-500 font-medium">
                      {note.videoProgress}%
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <>
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.map((message, index) => {
              const isLastAssistantMessage = index === messages.length - 1 && message.role === "assistant";
              const displayText = isLastAssistantMessage && !isLoading ? displayedContent : message.content;
              const isLastAndComplete = isLastAssistantMessage && !isLoading && displayedContent === message.content;
              const containsSavePrompt = message.content.includes("是否保存为笔记？");

              return (
                <div key={index}>
                  <div
                    className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                        message.role === "user"
                          ? "bg-blue-500 text-white"
                          : message.isAutoSummary
                          ? "bg-blue-50 border border-blue-200 text-slate-700"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {message.role === "user" ? (
                        message.content
                      ) : (
                        <div className="whitespace-pre-wrap">
                          {displayText}
                          {isLastAssistantMessage && isLoading && (
                            <span className="inline-block animate-pulse ml-1">▊</span>
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  {message.isAutoSummary && isLastAndComplete && containsSavePrompt && !pendingSummary && (
                    <div className="mt-2 ml-2 flex gap-2">
                      <button
                        onClick={() => handleSaveSummaryAsNote(message.content)}
                        className="rounded-lg bg-blue-500 px-4 py-2 text-xs font-medium text-white hover:bg-blue-600 transition-colors"
                      >
                        ✅ 保存笔记
                      </button>
                      <button
                        onClick={handleIgnoreSummary}
                        className="rounded-lg bg-slate-200 px-4 py-2 text-xs font-medium text-slate-600 hover:bg-slate-300 transition-colors"
                      >
                        跳过
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
            {isLoading && messages[messages.length - 1]?.role !== "assistant" && (
              <div className="flex justify-start">
                <div className="rounded-2xl bg-slate-100 px-4 py-3">
                  <div className="flex items-center gap-2 text-sm text-slate-500">
                    <div className="h-2 w-2 animate-bounce rounded-full bg-blue-500" style={{ animationDelay: "0ms" }} />
                    <div className="h-2 w-2 animate-bounce rounded-full bg-blue-500" style={{ animationDelay: "150ms" }} />
                    <div className="h-2 w-2 animate-bounce rounded-full bg-blue-500" style={{ animationDelay: "300ms" }} />
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="border-t border-blue-100 p-4">
            <div className="flex gap-2">
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder="输入你的问题..."
                className="flex-1 rounded-xl border border-blue-200 px-4 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                disabled={isLoading}
              />
              <button
                onClick={handleSend}
                disabled={!inputValue.trim() || isLoading}
                className="rounded-xl bg-blue-500 px-4 py-2 text-sm font-medium text-white hover:bg-blue-600 transition-colors disabled:bg-slate-300"
              >
                发送
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export default AIAssistant;
