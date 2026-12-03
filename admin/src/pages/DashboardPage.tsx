import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import { ErrorBox, Empty, StatusBadge } from "../components/Ui";
import { SkeletonBlock, SkeletonKpi } from "../components/Skeleton";
import {
  IconArrowRight,
  IconBook,
  IconCheckCircle,
  IconJobs,
  IconLayers,
  IconMinus,
  IconPlusCircle,
  IconReview,
  IconSpark,
  IconTrendDown,
  IconTrendUp,
  IconUsers,
} from "../components/Icons";
import { courseApi, parseApi } from "../services/api";
import { currentRole } from "../services/auth";
import type { AdminCourse, JobStats, ParseJobDetail, ReviewStatus } from "../types";

const DAY = 86_400_000;
const WEEK = 7 * DAY;

/** 趋势信息：dir=none 表示没有可比基期数据，界面显示「—」。 */
type Trend =
  | { dir: "up" | "down" | "flat"; pct: number; recent: number }
  | { dir: "up"; pct: null; recent: number }
  | { dir: "none" };

/**
 * 近 7 天 vs 前 7 天的变化。
 *
 * 为什么用「周同比」而不是留历史快照表：后台没有历史快照接口（不能改 api.ts），
 * 只能从 createdAt / finished_at 这类时间戳反推趋势。数据不足时诚实显示「—」，
 * 不编造一个假百分比。
 *
 * weights 可选：知识点卡片按 node_count 加权，否则「知识点总数」的趋势会退化成
 * 「新增了几门课」，指标与趋势口径不一致。
 */
function weeklyTrend(
  times: Array<string | null | undefined>,
  weights?: Array<number>
): Trend {
  const now = Date.now();
  let recent = 0;
  let prev = 0;
  times.forEach((raw, i) => {
    if (!raw) return;
    const t = new Date(raw).getTime();
    if (Number.isNaN(t)) return;
    const w = weights?.[i] ?? 1;
    if (t >= now - WEEK) recent += w;
    else if (t >= now - 2 * WEEK) prev += w;
  });
  if (recent === 0 && prev === 0) return { dir: "none" };
  if (prev === 0) return { dir: "up", pct: null, recent };
  const pct = Math.round(((recent - prev) / prev) * 100);
  if (pct === 0) return { dir: "flat", pct, recent };
  return { dir: pct > 0 ? "up" : "down", pct, recent };
}

export default function DashboardPage() {
  const nav = useNavigate();
  const role = (currentRole() ?? "").toUpperCase();
  const canReview = role === "ADMIN" || role === "OPERATOR";

  const [courses, setCourses] = useState<AdminCourse[]>([]);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [jobs, setJobs] = useState<ParseJobDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  useEffect(() => {
    (async () => {
      try {
        const [c, s, j] = await Promise.all([
          courseApi.list(),
          parseApi.stats(),
          parseApi.list(0, 5),
        ]);
        setCourses(c);
        setStats(s);
        setJobs(j.items);
        setErr("");
      } catch (ex) {
        setErr(ex instanceof Error ? ex.message : "加载失败");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const readyCourses = useMemo(
    () => courses.filter((c) => c.last_parse?.status === "READY"),
    [courses]
  );
  const totalNodes = useMemo(
    () => readyCourses.reduce((sum, c) => sum + (c.last_parse?.node_count ?? 0), 0),
    [readyCourses]
  );
  const pendingCourses = useMemo(
    () => courses.filter((c) => c.review_status === "PENDING"),
    [courses]
  );

  const statusCounts = useMemo(() => {
    const base: Record<ReviewStatus, number> = {
      PENDING: 0,
      APPROVED: 0,
      REJECTED: 0,
      OFFLINE: 0,
    };
    for (const c of courses) {
      const s = c.review_status;
      if (s && s in base) base[s] += 1;
    }
    return base;
  }, [courses]);

  const titleById = useMemo(() => {
    const m = new Map<string, string>();
    for (const c of courses) m.set(c.id, c.title);
    return m;
  }, [courses]);

  // 趋势：全部基于时间戳反推，没有可比基期就显示「—」
  const trendCourses = weeklyTrend(courses.map((c) => c.created_at));
  const trendReady = weeklyTrend(
    readyCourses.map((c) => c.last_parse?.finished_at)
  );
  const trendPending = weeklyTrend(pendingCourses.map((c) => c.created_at));
  const trendNodes = weeklyTrend(
    readyCourses.map((c) => c.last_parse?.finished_at),
    readyCourses.map((c) => c.last_parse?.node_count ?? 0)
  );

  if (err) {
    return (
      <Layout>
        <h1 className="page-title">概览</h1>
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <header>
        <h1 className="page-title">概览</h1>
        <p className="page-desc">课程结构、审核与解析任务的整体情况</p>
      </header>

      {/* ---------------------------------------------------- KPI 卡片 */}
      <section aria-label="关键指标" className="mt-5">
        {loading ? (
          <SkeletonKpi />
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label="课程总数"
              value={courses.length}
              trend={trendCourses}
              icon={<IconBook size={18} />}
              hint={`${courses.filter((c) => !c.group_id).length} 门未归类`}
            />
            <KpiCard
              label="已解析课程"
              value={readyCourses.length}
              trend={trendReady}
              icon={<IconCheckCircle size={18} />}
              hint={`占全部课程 ${pct(readyCourses.length, courses.length)}`}
              meter={progressOf(readyCourses.length, courses.length)}
            />
            <KpiCard
              label="待审核"
              value={pendingCourses.length}
              trend={trendPending}
              icon={<IconReview size={18} />}
              hint={pendingCourses.length ? "审核通过后才允许解析" : "没有积压"}
              tone={pendingCourses.length > 0 ? "warning" : "default"}
            />
            <KpiCard
              label="知识点总数"
              value={totalNodes}
              trend={trendNodes}
              icon={<IconSpark size={18} />}
              hint={
                readyCourses.length
                  ? `平均 ${Math.round(totalNodes / readyCourses.length)} 个 / 课`
                  : "暂无已解析课程"
              }
            />
          </div>
        )}
      </section>

      {/* ---------------------------------------------------- 状态分布 + 快捷操作 */}
      <section className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="card card-pad flex flex-col lg:col-span-2">
          <div className="card-head">
            <h2 className="section-title">课程状态分布</h2>
            <span className="text-xs muted">
              {loading ? "加载中…" : `共 ${courses.length} 门课程`}
            </span>
          </div>
          {loading ? (
            <div className="mt-4 flex items-center gap-6">
              <SkeletonBlock width={148} height={148} className="!rounded-full" />
              <div className="flex-1 space-y-3">
                {Array.from({ length: 4 }).map((_, i) => (
                  <SkeletonBlock key={i} width="70%" height={14} />
                ))}
              </div>
            </div>
          ) : courses.length === 0 ? (
            <Empty
              flat
              text="还没有课程"
              hint="先新建大课程与课程，上传视频后才能进入审核与解析流程"
              action={
                <Link to="/courses/new" className="btn btn-primary">
                  <IconPlusCircle size={16} />
                  新建课程
                </Link>
              }
            />
          ) : (
            <div className="mt-4 space-y-5">
              <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-center">
                <DonutChart counts={statusCounts} total={courses.length} />
                <ul className="w-full flex-1 space-y-2.5">
                  {STATUS_META.map((m) => {
                    const n = statusCounts[m.key];
                    return (
                      <li key={m.key} className="flex items-center gap-2 text-sm">
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-sm"
                          style={{ background: m.color }}
                          aria-hidden="true"
                        />
                        <span className="w-16 shrink-0">{m.label}</span>
                        <span className="w-12 shrink-0 font-semibold tabular-nums">
                          {n}
                        </span>
                        <span className="w-12 shrink-0 tabular-nums muted">
                          {pct(n, courses.length)}
                        </span>
                        <span className="ml-auto h-1.5 min-w-[40px] flex-1 overflow-hidden rounded-full bg-[var(--color-muted)]">
                          <span
                            className="block h-full rounded-full"
                            style={{
                              width: `${courses.length ? (n / courses.length) * 100 : 0}%`,
                              background: m.color,
                            }}
                          />
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>

              {/* 漏斗：审核 → 解析，用进度条做 KPI 对比（规范 §9.1） */}
              <div className="border-t border-[var(--color-border)] pt-4">
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-xs font-medium muted">转化情况</h3>
                  <span className="text-[11px] muted">审核是解析的成本闸门</span>
                </div>
                <div className="space-y-2.5">
                  <FunnelRow
                    label="审核通过率"
                    value={statusCounts.APPROVED}
                    total={courses.length}
                    tone="success"
                    caption={`${statusCounts.APPROVED} / ${courses.length} 门`}
                  />
                  <FunnelRow
                    label="解析覆盖率"
                    value={readyCourses.length}
                    total={Math.max(statusCounts.APPROVED, 0)}
                    tone="default"
                    caption={`${readyCourses.length} / ${statusCounts.APPROVED} 门已通过`}
                  />
                  <div className="flex items-center gap-3 text-xs">
                    <span className="w-24 shrink-0 muted">知识点总数</span>
                    <span className="font-semibold tabular-nums">{totalNodes}</span>
                    <span className="muted">
                      平均{" "}
                      {readyCourses.length
                        ? Math.round(totalNodes / readyCourses.length)
                        : 0}{" "}
                      个 / 课
                    </span>
                  </div>
                </div>
              </div>

              {/* 解析任务状态：与状态分布同卡，避免右侧快捷操作卡过高留白 */}
              {stats && (
                <div className="border-t border-[var(--color-border)] pt-4">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-xs font-medium muted">解析任务状态</h3>
                    <Link to="/jobs" className="text-link text-xs">
                      任务看板
                    </Link>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-xs sm:grid-cols-5">
                    <MiniStat label="排队" value={stats.queued} />
                    <MiniStat label="运行" value={stats.running} tone="info" />
                    <MiniStat label="完成" value={stats.ready} tone="success" />
                    <MiniStat label="失败" value={stats.failed} tone="danger" />
                    <MiniStat label="取消" value={stats.cancelled} />
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="card card-pad">
          <h2 className="section-title">快捷操作</h2>
          <div className="mt-3 space-y-2">
            <QuickAction
              icon={<IconPlusCircle size={16} />}
              label="新建课程"
              hint="创建课程并上传视频"
              onClick={() => nav("/courses/new")}
            />
            {canReview && (
              <QuickAction
                icon={<IconReview size={16} />}
                label={
                  pendingCourses.length
                    ? `去审核（${pendingCourses.length}）`
                    : "去审核"
                }
                hint="审核是解析的成本闸门"
                onClick={() => nav("/review")}
              />
            )}
            <QuickAction
              icon={<IconJobs size={16} />}
              label={
                stats && stats.queued + stats.running > 0
                  ? `解析任务（${stats.queued + stats.running} 进行中）`
                  : "解析任务"
              }
              hint="查看队列与历史任务"
              onClick={() => nav("/jobs")}
            />
            <QuickAction
              icon={<IconLayers size={16} />}
              label="大课程"
              hint="维护课程分组"
              onClick={() => nav("/groups")}
            />
            {role === "ADMIN" && (
              <QuickAction
                icon={<IconUsers size={16} />}
                label="用户管理"
                hint="分配角色与权限"
                onClick={() => nav("/users")}
              />
            )}
          </div>
        </div>
      </section>

      {/* ---------------------------------------------------- 近期解析任务 */}
      <section className="mt-6">
        <div className="card-head mb-3">
          <h2 className="section-title">近期解析任务</h2>
          <Link to="/jobs" className="text-link inline-flex items-center gap-1 text-sm">
            查看全部
            <IconArrowRight size={14} />
          </Link>
        </div>

        {loading ? (
          <div className="table-wrap">
            <table className="data-table">
              <tbody>
                {Array.from({ length: 5 }).map((_, i) => (
                  <tr key={i}>
                    <td>
                      <SkeletonBlock width="40%" height={12} />
                    </td>
                    <td>
                      <SkeletonBlock width={64} height={12} />
                    </td>
                    <td>
                      <SkeletonBlock width={54} height={12} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : jobs.length === 0 ? (
          <Empty
            text="还没有解析任务"
            hint="课程审核通过并上传视频后，在课程详情页触发解析"
            action={
              <Link to="/courses" className="btn btn-secondary">
                去课程列表
              </Link>
            }
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <caption className="sr-only">最近 5 条解析任务</caption>
              <thead>
                <tr>
                  <th scope="col">课程</th>
                  <th scope="col">状态</th>
                  <th scope="col">知识点</th>
                  <th scope="col">用时</th>
                  <th scope="col">发起时间</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => {
                  const title = titleById.get(j.courseId);
                  return (
                    <tr
                      key={j.id}
                      data-clickable="true"
                      tabIndex={0}
                      onClick={() => nav(`/courses/${j.courseId}`)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          nav(`/courses/${j.courseId}`);
                        }
                      }}
                    >
                      <td>
                        <span className="text-link font-medium">
                          {title ?? `课程 ${j.courseId.slice(0, 8)}`}
                        </span>
                      </td>
                      <td>
                        <StatusBadge status={j.status} />
                      </td>
                      <td className="tabular-nums">{j.nodeCount}</td>
                      <td className="tabular-nums">{durationText(j)}</td>
                      <td className="text-xs muted">{fmtTime(j.createdAt)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </Layout>
  );
}

/* ================================================================== 子组件 */

const STATUS_META: Array<{ key: ReviewStatus; label: string; color: string }> = [
  { key: "PENDING", label: "待审核", color: "var(--chart-pending)" },
  { key: "APPROVED", label: "已通过", color: "var(--chart-approved)" },
  { key: "REJECTED", label: "已驳回", color: "var(--chart-rejected)" },
  { key: "OFFLINE", label: "已下架", color: "var(--chart-offline)" },
];

function KpiCard({
  label,
  value,
  trend,
  icon,
  hint,
  meter,
  tone = "default",
}: {
  label: string;
  value: number;
  trend: Trend;
  icon: React.ReactNode;
  hint?: string;
  meter?: number;
  tone?: "default" | "warning";
}) {
  return (
    <div className="kpi-card">
      <div className="flex items-start justify-between gap-2">
        <span className="kpi-label">{label}</span>
        <span className="kpi-icon" aria-hidden="true">
          {icon}
        </span>
      </div>

      <div className="flex items-end justify-between gap-2">
        <span
          className="kpi-value"
          style={
            tone === "warning" && value > 0
              ? { color: "var(--color-warning-strong)" }
              : undefined
          }
        >
          {value.toLocaleString("zh-CN")}
        </span>
        <TrendPill trend={trend} />
      </div>

      {typeof meter === "number" ? (
        <div className="meter" aria-hidden="true">
          <div className="meter-fill" style={{ width: `${meter}%` }} />
        </div>
      ) : null}

      {hint && <span className="text-xs muted">{hint}</span>}
    </div>
  );
}

/** 趋势徽标：有可比基期显示百分比，无数据时显示「—」（规范要求）。 */
function TrendPill({ trend }: { trend: Trend }) {
  if (trend.dir === "none") {
    return (
      <span className="kpi-trend" data-dir="none" title="暂无历史数据，无法计算趋势">
        <span aria-hidden="true">—</span>
        <span className="sr-only">暂无历史数据</span>
      </span>
    );
  }

  if (trend.pct === null) {
    return (
      <span
        className="kpi-trend"
        data-dir="up"
        title={`近 7 天新增 ${trend.recent} 项，上一周期无数据`}
      >
        <IconTrendUp size={12} />
        +{trend.recent}
        <span className="sr-only">近 7 天新增 {trend.recent} 项</span>
      </span>
    );
  }

  if (trend.dir === "flat") {
    return (
      <span className="kpi-trend" data-dir="flat" title="与前 7 天持平">
        <IconMinus size={12} />
        持平
      </span>
    );
  }

  const Icon = trend.dir === "up" ? IconTrendUp : IconTrendDown;
  return (
    <span
      className="kpi-trend"
      data-dir={trend.dir}
      title={`近 7 天 ${trend.recent} 项，较前 7 天${trend.dir === "up" ? "增加" : "减少"} ${Math.abs(
        trend.pct
      )}%`}
    >
      <Icon size={12} />
      {trend.pct > 0 ? "+" : ""}
      {trend.pct}%
      <span className="sr-only">
        较前 7 天{trend.dir === "up" ? "增加" : "减少"} {Math.abs(trend.pct)}%
      </span>
    </span>
  );
}

/**
 * 纯 SVG 环形图（规范 §9.1：不引入图表库）。
 * 图例在右侧同时给出数字与百分比 —— 不能只靠颜色传达信息。
 */
function DonutChart({
  counts,
  total,
}: {
  counts: Record<ReviewStatus, number>;
  total: number;
}) {
  const R = 54;
  const STROKE = 18;
  const C = 2 * Math.PI * R;

  let offset = 0;
  const segments = STATUS_META.map((m) => {
    const value = counts[m.key];
    const len = total > 0 ? (value / total) * C : 0;
    const seg = { ...m, value, len, offset };
    offset += len;
    return seg;
  });

  const label = STATUS_META.map((m) => `${m.label} ${counts[m.key]}`).join("，");

  return (
    <div className="relative shrink-0">
      <svg
        width={148}
        height={148}
        viewBox="0 0 140 140"
        role="img"
        aria-label={`课程状态分布：${label}`}
      >
        <circle
          cx="70"
          cy="70"
          r={R}
          fill="none"
          stroke="var(--color-muted)"
          strokeWidth={STROKE}
        />
        {segments
          .filter((s) => s.len > 0)
          .map((s) => (
            <circle
              key={s.key}
              cx="70"
              cy="70"
              r={R}
              fill="none"
              stroke={s.color}
              strokeWidth={STROKE}
              strokeDasharray={`${s.len} ${C - s.len}`}
              strokeDashoffset={-s.offset}
              transform="rotate(-90 70 70)"
            >
              <title>{`${s.label}：${s.value} 门（${pct(s.value, total)}）`}</title>
            </circle>
          ))}
        <text
          x="70"
          y="66"
          textAnchor="middle"
          fontSize="24"
          fontWeight="700"
          fill="var(--color-foreground)"
        >
          {total}
        </text>
        <text
          x="70"
          y="86"
          textAnchor="middle"
          fontSize="11"
          fill="var(--color-muted-foreground)"
        >
          课程总数
        </text>
      </svg>
    </div>
  );
}

function QuickAction({
  icon,
  label,
  hint,
  onClick,
}: {
  icon: React.ReactNode;
  label: string;
  hint: string;
  onClick: () => void;
}) {
  return (
    <button type="button" className="quick-action w-full text-left" onClick={onClick}>
      <span className="quick-icon" aria-hidden="true">
        {icon}
      </span>
      <span className="min-w-0">
        <span className="block truncate font-medium">{label}</span>
        <span className="block truncate text-xs muted">{hint}</span>
      </span>
      <span className="ml-auto shrink-0 text-[var(--color-sidebar-muted)]" aria-hidden="true">
        <IconArrowRight size={15} />
      </span>
    </button>
  );
}

/** 转化对比行：标签 + 数值 + 进度条 + 比例与口径说明（图形与文字数字并列）。 */
function FunnelRow({
  label,
  value,
  total,
  tone,
  caption,
}: {
  label: string;
  value: number;
  total: number;
  tone: "default" | "success" | "info";
  caption?: string;
}) {
  const ratio = total > 0 ? Math.round((value / total) * 100) : 0;
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="w-24 shrink-0 muted">{label}</span>
      <span className="w-10 shrink-0 font-semibold tabular-nums">
        {ratio}%
      </span>
      <span className="meter min-w-[40px] flex-1">
        <span
          className="meter-fill"
          data-tone={tone === "default" ? undefined : tone}
          style={{ width: `${Math.max(0, Math.min(100, ratio))}%` }}
        />
      </span>
      {caption && <span className="shrink-0 muted">{caption}</span>}
    </div>
  );
}

function MiniStat({
  label,
  value,
  tone = "default",
}: {
  label: string;
  value: number;
  tone?: "default" | "info" | "success" | "danger";
}) {
  const color =
    tone === "success"
      ? "var(--color-success-strong)"
      : tone === "danger"
        ? "var(--color-destructive-strong)"
        : tone === "info"
          ? "var(--color-info-strong)"
          : "var(--color-foreground)";
  return (
    <div className="rounded-md bg-[var(--color-muted)] px-2 py-1.5">
      <div className="muted text-[11px]">{label}</div>
      <div className="font-semibold tabular-nums" style={{ color }}>
        {value}
      </div>
    </div>
  );
}

/* ================================================================== 工具 */

function pct(part: number, total: number): string {
  if (!total) return "0%";
  return `${Math.round((part / total) * 100)}%`;
}

function progressOf(part: number, total: number): number {
  if (!total) return 0;
  return Math.round((part / total) * 100);
}

/**
 * 任务用时。
 *
 * 只用 startedAt → finishedAt 计算。队列化之前的历史任务 started_at 为 NULL，
 * 若退化成 createdAt 会得到「8 小时」这类假数据（历史库里有 createdAt 与
 * finishedAt 相差 8 小时的行，是早期批量导入的脏数据）——宁可显示「—」也不编数字。
 */
function durationText(j: ParseJobDetail): string {
  if (!j.startedAt) return "—";
  const start = new Date(j.startedAt).getTime();
  const end = j.finishedAt ? new Date(j.finishedAt).getTime() : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end) || end < start) return "—";
  const sec = Math.round((end - start) / 1000);
  if (sec < 60) return `${sec} 秒`;
  const min = Math.floor(sec / 60);
  const rest = sec % 60;
  return rest ? `${min} 分 ${rest} 秒` : `${min} 分`;
}

function fmtTime(s: string | null | undefined): string {
  if (!s) return "—";
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}
