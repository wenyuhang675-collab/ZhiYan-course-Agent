import { useEffect, useMemo, useRef, useState } from "react";
import { assetApi, fmtDur, fmtEta, fmtSize, type VideoAsset } from "../services/assetApi";
import { useGetCoursesQuery } from "../services/courseApi";

/** 后台管理场景下的固定上传者标识（不做用户隔离，仅作为审计字段） */
const ADMIN_USER = "admin";

interface ParsedCourse {
  course_id: string;
  title: string;
  node_count: number;
  duration: number;
}

const MyVideosPage = () => {
  const { data: platformCourses } = useGetCoursesQuery();

  const [assets, setAssets] = useState<VideoAsset[]>([]);
  const [parsed, setParsed] = useState<ParsedCourse[]>([]);
  const [loading, setLoading] = useState(true);

  const [courseId, setCourseId] = useState("");
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);

  /** course_id -> 已解析知识点数 */
  const parsedMap = useMemo(() => {
    const m = new Map<string, ParsedCourse>();
    parsed.forEach((p) => m.set(p.course_id, p));
    return m;
  }, [parsed]);

  const load = async () => {
    try {
      const [list, pc] = await Promise.all([assetApi.list(ADMIN_USER), assetApi.parsedCourses()]);
      setAssets(list.assets);
      setParsed(pc.courses);
      setError("");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  // 有资产在解析中时轮询进度
  const activeSig = assets
    .filter((a) => a.status === "ANALYZING" || a.status === "UPLOADED")
    .map((a) => `${a.id}:${a.status}`)
    .join(",");

  useEffect(() => {
    if (!activeSig) return;
    const ids = activeSig.split(",").map((s) => s.split(":")[0]);

    const timer = window.setInterval(() => {
      void (async () => {
        let anyDone = false;
        for (const id of ids) {
          try {
            const st = await assetApi.status(id, ADMIN_USER);
            setAssets((prev) =>
              prev.map((item) =>
                item.id === id
                  ? {
                      ...item,
                      status: st.status,
                      status_label: st.status_label,
                      stage: st.stage,
                      stage_label: st.stage_label,
                      stage_detail: st.stage_detail,
                      progress: st.progress,
                      eta_seconds: st.eta_seconds,
                      node_count: st.node_count,
                      error_message: st.error_message
                    }
                  : item
              )
            );
            if (st.status === "READY" || st.status === "FAILED") anyDone = true;
          } catch {
            /* 单条失败不影响其他 */
          }
        }
        // 有完成的 → 刷新一次列表与已解析课程
        if (anyDone) await load();
      })();
    }, 3000);

    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSig]);

  const doUpload = async (file: File) => {
    if (!courseId) {
      setError("请先选择这个视频要绑定到哪门课程");
      return;
    }
    setUploading(true);
    setUploadPct(0);
    setError("");
    setNotice("");

    const selected = platformCourses?.find((c) => c.id === courseId);

    try {
      const asset = await new Promise<VideoAsset & { dedup: boolean }>((resolve, reject) => {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("course_id", courseId);
        fd.append("title", title.trim() || selected?.title || file.name.replace(/\.[^.]+$/, ""));
        fd.append("user_id", ADMIN_USER);
        fd.append("auto_analyze", "true");

        const xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/assets/upload");
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable) setUploadPct(Math.round((e.loaded / e.total) * 100));
        };
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            try {
              resolve(JSON.parse(xhr.responseText));
            } catch {
              reject(new Error("返回格式异常"));
            }
          } else {
            try {
              const body = JSON.parse(xhr.responseText) as { detail?: string };
              reject(new Error(body.detail || `HTTP ${xhr.status}`));
            } catch {
              reject(new Error(`HTTP ${xhr.status}`));
            }
          }
        };
        xhr.onerror = () => reject(new Error("上传失败（网络错误）"));
        xhr.send(fd);
      });

      setTitle("");
      await load();
      setNotice(
        asset.dedup
          ? "检测到相同视频，已复用之前的解析结果（秒传），无需重新解析"
          : "上传完成，已开始后台解析。可以离开本页，完成后会自动更新"
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setUploading(false);
      setUploadPct(0);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const onPick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) void doUpload(f);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files?.[0];
    if (f) void doUpload(f);
  };

  const onAnalyze = async (a: VideoAsset) => {
    try {
      await assetApi.analyze(a.id, ADMIN_USER);
      setAssets((prev) =>
        prev.map((x) =>
          x.id === a.id
            ? { ...x, status: "UPLOADED", status_label: "待解析", error_message: null, progress: 0 }
            : x
        )
      );
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const onDelete = async (a: VideoAsset) => {
    if (!window.confirm(`确定删除《${a.title}》？该课程的知识点与索引会一并删除。`)) return;
    try {
      await assetApi.remove(a.id, ADMIN_USER);
      setAssets((prev) => prev.filter((x) => x.id !== a.id));
      await load();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const ready = assets.filter((a) => a.status === "READY").length;
  const analyzing = assets.filter((a) => a.status === "ANALYZING").length;
  const selectedParsed = courseId ? parsedMap.get(courseId) : undefined;

  if (loading) {
    return <div className="text-sm text-slate-500">加载中…</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <span className="text-xs uppercase tracking-wide text-brand">后台管理</span>
          <h1 className="text-2xl font-semibold text-slate-800">视频管理</h1>
          <p className="mt-1 text-sm text-slate-500">
            给课程上传视频。系统会切分知识点、识别画面文字、转写语音，完成后学生即可在播放页提问。
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <span className="rounded-full bg-slate-100 px-3 py-1 text-slate-600">
            上传记录 {assets.length}
          </span>
          <span className="rounded-full bg-blue-50 px-3 py-1 text-blue-700">
            已解析课程 {parsed.length}
          </span>
          {analyzing > 0 && (
            <span className="rounded-full bg-amber-50 px-3 py-1 text-amber-700">
              解析中 {analyzing}
            </span>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {notice}
        </div>
      )}

      {/* 上传区 */}
      <div className="rounded-3xl bg-white p-5 shadow-soft">
        <h2 className="text-sm font-semibold text-slate-700">上传视频并绑定课程</h2>
        <p className="mt-1 text-xs text-slate-500">
          一门课对应一个视频。知识点会归属到所选课程下，学生在该课程的播放页即可对话。
        </p>

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">
              绑定课程 <span className="text-red-500">*</span>
            </span>
            <select
              value={courseId}
              onChange={(e) => setCourseId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-brand"
            >
              <option value="">请选择课程…</option>
              {(platformCourses ?? []).map((c) => {
                const p = parsedMap.get(c.id);
                return (
                  <option key={c.id} value={c.id}>
                    {c.title}
                    {p ? `（已解析 ${p.node_count} 个知识点）` : "（未上传视频）"}
                  </option>
                );
              })}
            </select>
          </label>

          <label className="block">
            <span className="mb-1 block text-xs font-medium text-slate-600">
              视频标题（留空用课程名）
            </span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={
                platformCourses?.find((c) => c.id === courseId)?.title ?? "例如：2.3.1 同步与互斥"
              }
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-brand"
            />
          </label>
        </div>

        {selectedParsed && (
          <div className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">
            该课程已有 {selectedParsed.node_count} 个知识点（{fmtDur(selectedParsed.duration)}）。
            重新上传会覆盖原有的知识点与索引。
          </div>
        )}

        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (courseId) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`mt-4 rounded-2xl border-2 border-dashed p-6 text-center transition ${
            !courseId
              ? "border-slate-200 bg-slate-50 opacity-60"
              : dragging
              ? "border-brand bg-blue-50/60"
              : "border-slate-200 hover:border-brand"
          }`}
        >
          {uploading ? (
            <div className="space-y-3">
              <p className="text-sm font-medium text-slate-700">正在上传… {uploadPct}%</p>
              <div className="mx-auto h-2 w-full max-w-md overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-brand transition-all"
                  style={{ width: `${uploadPct}%` }}
                />
              </div>
              <p className="text-xs text-slate-500">上传完成后自动开始解析</p>
            </div>
          ) : (
            <>
              <div className="mb-2 text-2xl">📼</div>
              <p className="text-sm text-slate-700">
                {courseId ? (
                  <>
                    拖拽视频到这里，或
                    <button
                      type="button"
                      onClick={() => fileRef.current?.click()}
                      className="mx-1 text-brand hover:underline"
                    >
                      点击选择文件
                    </button>
                  </>
                ) : (
                  <span className="text-slate-400">请先在上方选择要绑定的课程</span>
                )}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                支持 mp4 / mov / mkv / avi / webm，单文件不超过 500MB
              </p>
            </>
          )}
          <input ref={fileRef} type="file" accept="video/*" onChange={onPick} className="hidden" />
        </div>
      </div>

      {/* 上传记录 */}
      <div>
        <h2 className="mb-3 text-sm font-semibold text-slate-700">上传记录</h2>
        {assets.length === 0 ? (
          <div className="rounded-2xl bg-white p-10 text-center shadow-soft">
            <p className="text-sm text-slate-500">还没有上传过视频</p>
            <p className="mt-1 text-xs text-slate-400">上传后这里会显示解析进度</p>
          </div>
        ) : (
          <div className="space-y-3">
            {assets.map((a) => (
              <AssetCard
                key={a.id}
                asset={a}
                courseTitle={
                  platformCourses?.find((c) => c.id === (a.course_id ?? a.slug))?.title ?? ""
                }
                onAnalyze={() => void onAnalyze(a)}
                onDelete={() => void onDelete(a)}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ 单条记录 */

function AssetCard({
  asset: a,
  courseTitle,
  onAnalyze,
  onDelete
}: {
  asset: VideoAsset;
  courseTitle: string;
  onAnalyze: () => void;
  onDelete: () => void;
}) {
  const pct = Math.round((a.progress || 0) * 100);
  const isAnalyzing = a.status === "ANALYZING" || a.status === "UPLOADED";
  const isReady = a.status === "READY";
  const isFailed = a.status === "FAILED";

  const statusTone = isReady
    ? "bg-emerald-50 text-emerald-700"
    : isFailed
    ? "bg-red-50 text-red-700"
    : "bg-amber-50 text-amber-700";

  return (
    <div className="rounded-2xl bg-white p-5 shadow-soft">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate text-base font-semibold text-slate-800">{a.title}</h3>
            <span className={`rounded-full px-2 py-0.5 text-xs ${statusTone}`}>
              {a.status_label}
            </span>
            {isReady && a.node_count > 0 && (
              <span className="rounded-full bg-blue-50 px-2 py-0.5 text-xs text-blue-700">
                {a.node_count} 个知识点
              </span>
            )}
          </div>
          <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
            {courseTitle && (
              <span className="text-slate-600">
                绑定课程：<span className="font-medium">{courseTitle}</span>
              </span>
            )}
            <span>{fmtSize(a.size_bytes)}</span>
            {a.duration > 0 && <span>时长 {fmtDur(a.duration)}</span>}
          </div>
        </div>

        <div className="flex shrink-0 gap-2">
          {isReady && (
            <a
              href={`/player/${a.course_id ?? a.slug}`}
              className="rounded-lg bg-brand px-3 py-1.5 text-xs font-medium text-white transition hover:bg-brand-dark"
            >
              去播放页
            </a>
          )}
          {(isFailed || isReady) && !isAnalyzing && (
            <button
              type="button"
              onClick={onAnalyze}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-600 transition hover:border-brand hover:text-brand"
            >
              {isFailed ? "重新解析" : "重新切分"}
            </button>
          )}
          <button
            type="button"
            onClick={onDelete}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-500 transition hover:border-red-300 hover:text-red-600"
          >
            删除
          </button>
        </div>
      </div>

      {isAnalyzing && (
        <div className="mt-4">
          <div className="mb-1.5 flex items-center justify-between text-xs">
            <span className="text-slate-600">
              {a.status === "UPLOADED" ? "等待开始…" : a.stage_label || "准备中…"}
              {a.stage_detail && <span className="text-slate-400"> · {a.stage_detail}</span>}
            </span>
            <span className="flex items-center gap-2">
              <span className="tabular-nums text-slate-500">{pct}%</span>
              {a.eta_seconds != null && (
                <span className="text-slate-400">{fmtEta(a.eta_seconds)}</span>
              )}
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-brand transition-all duration-500"
              style={{ width: `${Math.max(2, pct)}%` }}
            />
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400">
            解析在后台进行，可以离开本页；完成后自动更新
          </p>
        </div>
      )}

      {isFailed && a.error_message && (
        <div className="mt-3 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          <span className="font-medium">解析失败：</span>
          {a.error_message}
        </div>
      )}
    </div>
  );
}

export default MyVideosPage;
