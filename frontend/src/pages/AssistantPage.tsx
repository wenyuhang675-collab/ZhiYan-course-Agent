import { useEffect, useState } from 'react';
import ChatPanel from '../components/ChatPanel';
import { summaryApi, type PlatformCourse } from '../services/aiApi';

const AssistantPage = () => {
  const [courses, setCourses] = useState<PlatformCourse[]>([]);
  const [loading, setLoading] = useState(true);

  // 课程范围数据仍拉取，但只在对话空态时作为建议来源，不再占右侧栏
  useEffect(() => {
    void summaryApi
      .courses()
      .then((data) => setCourses(data.courses ?? []))
      .catch(() => {
        /* 拉不到不影响对话 */
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="mx-auto flex h-[calc(100vh-9rem)] min-h-[560px] w-full max-w-5xl flex-col">
      <header className="shrink-0 pb-3">
        <h1 className="text-lg font-semibold text-foreground">AI 学习助手</h1>
        <p className="mt-0.5 text-xs text-muted-foreground">
          跨课程检索知识点、翻看笔记、查看学习进度
        </p>
      </header>

      <div className="min-h-0 flex-1">
        <ChatPanel
          mode="summary"
          suggestionsFromCourses={loading ? undefined : courses.map((c) => c.title)}
        />
      </div>
    </div>
  );
};

export default AssistantPage;
