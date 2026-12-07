import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import ChatPanel from '../components/ChatPanel';
import { summaryApi, type PlatformCourse } from '../services/aiApi';
import { BookIcon, ChevronRightIcon, SparkIcon } from '../shared/icons';
import { Skeleton, btnGhost } from '../shared/ui';

const AssistantPage = () => {
  const [courses, setCourses] = useState<PlatformCourse[]>([]);
  const [stats, setStats] = useState<{ courses: number; nodes: number } | null>(null);
  const [loading, setLoading] = useState(true);

  // 右侧栏：告诉用户「我能回答的范围」。失败不影响对话主流程。
  useEffect(() => {
    void summaryApi
      .courses()
      .then((data) => {
        setCourses(data.courses ?? []);
        setStats({ courses: data.stats?.courses ?? 0, nodes: data.stats?.nodes ?? 0 });
      })
      .catch(() => {
        /* 侧栏失败静默，对话仍可用 */
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-accent">AI 学习助手</p>
        <h1 className="text-2xl font-semibold text-foreground sm:text-3xl">跨课程提问</h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          能跨课程检索知识点、翻看你的笔记和学习进度。看视频时想问「这一段讲的什么」，
          请到播放页右侧的课程助手提问。
        </p>
      </header>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div className="h-[calc(100vh-16rem)] min-h-[520px]">
          <ChatPanel mode="summary" />
        </div>

        <aside className="space-y-3">
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
              <BookIcon className="h-4 w-4 text-accent" aria-hidden="true" />
              我能回答的范围
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {stats ? `${stats.courses} 门课程 · ${stats.nodes} 个知识点已解析` : '加载中…'}
            </p>
            <div className="mt-3 space-y-2">
              {loading &&
                Array.from({ length: 3 }).map((_, index) => (
                  <Skeleton key={index} className="h-12 w-full" />
                ))}
              {!loading &&
                courses.map((c) => (
                  <div key={c.id} className="rounded-lg bg-muted px-3 py-2">
                    <div className="truncate text-xs font-medium text-foreground">{c.title}</div>
                    <div className="mt-0.5 text-[11px] text-muted-foreground">
                      {c.node_count} 个知识点 · {Math.round(c.duration / 60)} 分钟
                    </div>
                  </div>
                ))}
              {!loading && !courses.length && (
                <p className="py-4 text-center text-xs text-muted-foreground">还没有课程接入解析</p>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-border bg-accent-soft p-4">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold text-accent">
              <SparkIcon className="h-3.5 w-3.5" aria-hidden="true" />
              两个助手的分工
            </h2>
            <dl className="mt-2 space-y-2 text-[11px] leading-relaxed text-foreground/80">
              <div>
                <dt className="font-semibold text-foreground">本页（跨课程）</dt>
                <dd>找课程、找知识点、翻笔记、看进度</dd>
              </div>
              <div>
                <dt className="font-semibold text-foreground">播放页右侧（课程助手）</dt>
                <dd>结合你看到的时间点，解释「这一段」</dd>
              </div>
            </dl>
          </div>

          <Link to="/courses" className={`${btnGhost} w-full`}>
            去课程中心
            <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />
          </Link>
        </aside>
      </div>
    </div>
  );
};

export default AssistantPage;
