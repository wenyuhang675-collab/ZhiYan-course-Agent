import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Layout from "../components/Layout";
import { Empty, ErrorBox, Loading } from "../components/Ui";
import { ReviewBadge } from "../components/Badges";
import { http } from "../services/http";
import { currentRole } from "../services/auth";
import type { ReviewCounts, ReviewItem } from "../types";

/** 内容审核（运营 + 管理员）。 */
export default function ReviewPage() {
  const [tab, setTab] = useState<"pending" | "reviewed">("pending");
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [stats, setStats] = useState<ReviewCounts | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const myRole = currentRole();

  async function reload() {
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
      setErr(ex instanceof Error ? ex.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  async function act(courseId: string, action: "approve" | "reject" | "offline" | "re-online") {
    let note = "";
    if (action === "reject") {
      const input = prompt("驳回原因（必填，会展示给上传者）：");
      if (input === null) return;
      if (!input.trim()) {
        setErr("驳回必须填写原因");
        return;
      }
      note = input.trim();
    } else if (action === "offline") {
      const input = prompt("下架原因（可选）：");
      if (input === null) return;
      note = input.trim();
    } else if (action === "approve") {
      if (!confirm("确认审核通过？通过后该课程可触发解析（每次约 ¥0.25）。")) return;
    }

    setBusy(courseId);
    setErr("");
    setNotice("");
    try {
      await http.post(`/api/admin/review/${courseId}/${action}`, { note });
      const label =
        action === "approve"
          ? "已通过"
          : action === "reject"
            ? "已驳回"
            : action === "offline"
              ? "已下架"
              : "已重新上架";
      setNotice(label);
      await reload();
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "操作失败");
    } finally {
      setBusy("");
    }
  }

  if (!myRole || (myRole !== "ADMIN" && myRole !== "OPERATOR")) {
    return (
      <Layout>
        <ErrorBox message="只有运营或管理员可以访问审核" />
      </Layout>
    );
  }

  return (
    <Layout>
      <h1 className="text-2xl font-semibold text-gray-900">内容审核</h1>
      <p className="mt-1 text-sm text-gray-500">
        审核通过后才允许触发解析。审核是成本闸门 —— 每次解析约 ¥0.25。
      </p>

      {err && <div className="mt-4"><ErrorBox message={err} /></div>}
      {notice && (
        <div className="mt-4 rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700">
          {notice}
        </div>
      )}

      {stats && (
        <div className="mt-5 flex flex-wrap gap-5 rounded-lg border border-gray-200 bg-white px-5 py-3 text-sm">
          <span className="text-gray-500">
            待审核 <b className="text-amber-600">{stats.pending}</b>
          </span>
          <span className="text-gray-500">
            已通过 <b className="text-green-600">{stats.approved}</b>
          </span>
          <span className="text-gray-500">
            已驳回 <b className="text-red-600">{stats.rejected}</b>
          </span>
          <span className="text-gray-500">
            已下架 <b className="text-gray-700">{stats.offline}</b>
          </span>
        </div>
      )}

      <div className="mt-5 flex gap-2">
        <button
          onClick={() => setTab("pending")}
          className={`rounded-lg px-3 py-1.5 text-sm ${
            tab === "pending"
              ? "bg-blue-600 text-white"
              : "border border-gray-300 text-gray-700 hover:bg-gray-50"
          }`}
        >
          待审核{stats ? `（${stats.pending}）` : ""}
        </button>
        <button
          onClick={() => setTab("reviewed")}
          className={`rounded-lg px-3 py-1.5 text-sm ${
            tab === "reviewed"
              ? "bg-blue-600 text-white"
              : "border border-gray-300 text-gray-700 hover:bg-gray-50"
          }`}
        >
          已处理
        </button>
      </div>

      <div className="mt-3">
        {loading ? (
          <Loading />
        ) : items.length === 0 ? (
          <Empty text={tab === "pending" ? "没有待审核的内容" : "还没有审核记录"} />
        ) : (
          <div className="space-y-2">
            {items.map((it) => (
              <div
                key={it.id}
                className="rounded-lg border border-gray-200 bg-white p-4"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <Link
                        to={`/courses/${it.id}`}
                        className="font-medium text-blue-600 hover:underline"
                      >
                        {it.title}
                      </Link>
                      <ReviewBadge status={it.review_status} />
                    </div>
                    <div className="mt-1 text-xs text-gray-500">
                      <span className="font-mono">{it.code}</span>
                      <span className="mx-2">·</span>
                      上传于 {it.created_at ? new Date(it.created_at).toLocaleString("zh-CN") : "—"}
                    </div>
                    {it.review_note && (
                      <div className="mt-2 rounded bg-gray-50 px-2 py-1 text-xs text-gray-600">
                        审核意见：{it.review_note}
                      </div>
                    )}
                  </div>

                  <div className="flex shrink-0 gap-2">
                    {it.review_status === "PENDING" && (
                      <>
                        <button
                          disabled={busy === it.id}
                          onClick={() => act(it.id, "approve")}
                          className="rounded-lg bg-green-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-green-700 disabled:opacity-50"
                        >
                          通过
                        </button>
                        <button
                          disabled={busy === it.id}
                          onClick={() => act(it.id, "reject")}
                          className="rounded-lg border border-red-300 px-3 py-1.5 text-xs text-red-600 hover:bg-red-50 disabled:opacity-50"
                        >
                          驳回
                        </button>
                      </>
                    )}
                    {it.review_status === "APPROVED" && (
                      <button
                        disabled={busy === it.id}
                        onClick={() => act(it.id, "offline")}
                        className="rounded-lg border border-gray-300 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      >
                        下架
                      </button>
                    )}
                    {it.review_status === "OFFLINE" && (
                      <button
                        disabled={busy === it.id}
                        onClick={() => act(it.id, "re-online")}
                        className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                      >
                        重新上架
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Layout>
  );
}
