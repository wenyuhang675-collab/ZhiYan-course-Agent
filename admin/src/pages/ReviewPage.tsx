import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Layout from "../components/Layout";
import { Empty, ErrorBox } from "../components/Ui";
import { ReviewBadge } from "../components/Badges";
import { SkeletonCards } from "../components/Skeleton";
import { useDialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { IconReview } from "../components/Icons";
import { http } from "../services/http";
import { currentRole } from "../services/auth";
import type { ReviewCounts, ReviewItem } from "../types";

type Tab = "pending" | "reviewed";
type Action = "approve" | "reject" | "offline" | "re-online";

const ACTION_LABEL: Record<Action, string> = {
  approve: "已通过",
  reject: "已驳回",
  offline: "已下架",
  "re-online": "已重新上架",
};

/** 内容审核（运营 + 管理员）。 */
export default function ReviewPage() {
  const toast = useToast();
  const dialog = useDialog();
  const [tab, setTab] = useState<Tab>("pending");
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [stats, setStats] = useState<ReviewCounts | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");
  const myRole = currentRole();

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const [list, s] = await Promise.all([
        http.get<ReviewItem[]>(
          tab === "pending"
            ? "/api/admin/review/pending"
            : "/api/admin/review/reviewed"
        ),
        http.get<ReviewCounts>("/api/admin/review/stats"),
      ]);
      setItems(list);
      setStats(s);
      setErr("");
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "加载失败";
      setErr(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  useEffect(() => {
    void reload();
  }, [reload]);

  async function act(courseId: string, action: Action, courseTitle: string) {
    let note = "";

    if (action === "reject") {
      const input = await dialog.prompt({
        title: "驳回原因",
        label: "原因",
        message: "驳回原因会展示给上传者，便于其修改后重新提交。",
        placeholder: "如：视频画面模糊，需重新上传",
        required: true,
        confirmText: "确认驳回",
        danger: true,
      });
      if (input === null) return;
      note = input.trim();
    } else if (action === "offline") {
      const input = await dialog.prompt({
        title: "下架原因",
        label: "原因（可选）",
        message: "下架后前台立即不可见，数据保留，可重新上架。",
        placeholder: "如：内容需按大纲调整",
        confirmText: "确认下架",
      });
      if (input === null) return;
      note = input.trim();
    } else if (action === "approve") {
      const ok = await dialog.confirm({
        title: "审核通过",
        message: (
          <>
            确认通过「<b>{courseTitle}</b>」？
            <br />
            通过后该课程可触发解析，每次约 ¥0.25。
          </>
        ),
        confirmText: "通过",
      });
      if (!ok) return;
    }

    setBusy(courseId);
    try {
      await http.post(`/api/admin/review/${courseId}/${action}`, { note });
      toast.success(`「${courseTitle}」${ACTION_LABEL[action]}`);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "操作失败");
      toast.error(ex instanceof Error ? ex.message : "操作失败");
    } finally {
      setBusy("");
    }
  }

  const pendingCount = stats?.pending ?? 0;
  const approvedCount = stats?.approved ?? 0;

  const emptyState = useMemo(() => {
    if (tab === "pending") {
      return (
        <Empty
          icon={<IconReview size={26} />}
          text="没有待审核的内容"
          hint="上传者提交课程后会出现在这里；审核通过后才允许触发解析"
          action={
            <Link to="/courses" className="btn btn-secondary">
              去课程列表
            </Link>
          }
        />
      );
    }
    return (
      <Empty
        icon={<IconReview size={26} />}
        text="还没有审核记录"
        hint="通过、驳回、下架操作都会记录在这里"
        action={
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setTab("pending")}
          >
            查看待审核
          </button>
        }
      />
    );
  }, [tab]);

  if (!myRole || (myRole !== "ADMIN" && myRole !== "OPERATOR")) {
    return (
      <Layout>
        <h1 className="page-title">内容审核</h1>
        <div className="mt-4">
          <ErrorBox message="只有运营或管理员可以访问审核" />
        </div>
      </Layout>
    );
  }

  return (
    <Layout>
      <header>
        <h1 className="page-title">内容审核</h1>
        <p className="page-desc">
          审核通过后才允许触发解析。审核是成本闸门 —— 每次解析约 ¥0.25。
        </p>
      </header>

      {err && (
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      )}

      {stats && (
        <div className="card mt-4 flex flex-wrap gap-x-6 gap-y-2 px-5 py-3 text-sm">
          <span className="muted">
            待审核{" "}
            <b className="text-[var(--color-warning-strong)]">{stats.pending}</b>
          </span>
          <span className="muted">
            已通过{" "}
            <b className="text-[var(--color-success-strong)]">{stats.approved}</b>
          </span>
          <span className="muted">
            已驳回{" "}
            <b className="text-[var(--color-destructive-strong)]">
              {stats.rejected}
            </b>
          </span>
          <span className="muted">
            已下架{" "}
            <b className="text-[var(--color-foreground)]">{stats.offline}</b>
          </span>
        </div>
      )}

      <div className="mt-4 flex gap-2" role="tablist" aria-label="审核列表切换">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "pending"}
          onClick={() => setTab("pending")}
          className={`btn btn-sm ${tab === "pending" ? "btn-primary" : "btn-secondary"}`}
        >
          待审核{stats ? `（${pendingCount}）` : ""}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "reviewed"}
          onClick={() => setTab("reviewed")}
          className={`btn btn-sm ${tab === "reviewed" ? "btn-primary" : "btn-secondary"}`}
        >
          已处理
        </button>
      </div>

      <div className="mt-3">
        {loading ? (
          <SkeletonCards rows={4} />
        ) : items.length === 0 ? (
          emptyState
        ) : (
          <div className="space-y-2">
            {items.map((it) => (
              <article key={it.id} className="card p-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/courses/${it.id}`}
                        className="text-link font-medium"
                      >
                        {it.title}
                      </Link>
                      <ReviewBadge status={it.review_status} />
                    </div>
                    <div className="mt-1 text-xs muted">
                      <span className="font-mono">{it.code}</span>
                      <span className="mx-2" aria-hidden="true">
                        ·
                      </span>
                      上传于{" "}
                      {it.created_at
                        ? new Date(it.created_at).toLocaleString("zh-CN")
                        : "—"}
                    </div>
                    {it.review_note && (
                      <div className="mt-2 rounded bg-[var(--color-muted)] px-2 py-1 text-xs muted">
                        审核意见：{it.review_note}
                      </div>
                    )}
                  </div>

                  <div className="flex shrink-0 flex-wrap gap-2">
                    {it.review_status === "PENDING" && (
                      <>
                        <button
                          type="button"
                          disabled={busy === it.id}
                          onClick={() => act(it.id, "approve", it.title)}
                          className="btn btn-sm"
                          style={{
                            background: "var(--color-success)",
                            color: "var(--color-on-accent)",
                          }}
                        >
                          {busy === it.id ? (
                            <span className="spinner" aria-hidden="true" />
                          ) : null}
                          通过
                        </button>
                        <button
                          type="button"
                          disabled={busy === it.id}
                          onClick={() => act(it.id, "reject", it.title)}
                          className="btn btn-sm btn-secondary"
                          style={{ color: "var(--color-destructive-strong)" }}
                        >
                          驳回
                        </button>
                      </>
                    )}
                    {it.review_status === "APPROVED" && (
                      <button
                        type="button"
                        disabled={busy === it.id}
                        onClick={() => act(it.id, "offline", it.title)}
                        className="btn btn-sm btn-secondary"
                      >
                        下架
                      </button>
                    )}
                    {it.review_status === "OFFLINE" && (
                      <button
                        type="button"
                        disabled={busy === it.id}
                        onClick={() => act(it.id, "re-online", it.title)}
                        className="btn btn-sm btn-primary"
                      >
                        重新上架
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {approvedCount > 0 && tab === "pending" && items.length > 0 && (
        <p className="mt-4 text-xs muted">
          已有 {approvedCount} 门课程通过审核，可前往课程详情页触发解析。
        </p>
      )}
    </Layout>
  );
}
