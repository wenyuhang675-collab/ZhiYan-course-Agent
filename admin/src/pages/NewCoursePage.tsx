import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import Breadcrumb from "../components/Breadcrumb";
import { FieldError, LoadingButton, NoticeBox } from "../components/Ui";
import { useToast } from "../components/Toast";
import { courseApi, groupApi } from "../services/api";
import { getToken } from "../services/http";
import type { CourseGroup } from "../types";

/** 单文件上限（DashScope 限制 100MB，留 5MB 余量给 multipart 开销） */
const MAX_BYTES = 105 * 1024 * 1024;

/**
 * 新建课程并上传视频。
 *
 * 流程：填标题 -> 选大课程 -> 选文件 -> 创建课程 -> 上传 -> 跳详情页
 *
 * 为什么合并成一步：分两步做（先建课再上传）要多跳一次页面，
 * 且建完课忘记传视频会导致课程处于「无视频」状态，后台概览里显示为待解析。
 */
export default function NewCoursePage() {
  const nav = useNavigate();
  const toast = useToast();
  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [title, setTitle] = useState("");
  const [groupId, setGroupId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState("");

  // 错误按字段就近显示（规范 §6），不再只在顶部一条
  const [titleErr, setTitleErr] = useState("");
  const [fileErr, setFileErr] = useState("");

  useEffect(() => {
    groupApi
      .list()
      .then(setGroups)
      .catch(() => setGroups([]));
  }, []);

  async function submit() {
    let bad = false;
    if (!title.trim()) {
      setTitleErr("请填写课程标题");
      bad = true;
    }
    if (!file) {
      setFileErr("请选择视频文件");
      bad = true;
    } else if (file.size > MAX_BYTES) {
      setFileErr(
        `文件 ${(file.size / 1024 / 1024).toFixed(1)}MB 超过上限 105MB` +
          "（DashScope 单文件限制 100MB）"
      );
      bad = true;
    }
    if (bad) {
      toast.error("请先修正表单中的错误");
      return;
    }
    if (!file) return;

    setBusy(true);
    try {
      setStage("创建课程…");
      const course = await courseApi.create({
        title: title.trim(),
        group_id: groupId || undefined,
      });

      setStage(`上传视频（${(file.size / 1024 / 1024).toFixed(0)}MB）…`);
      const form = new FormData();
      form.append("file", file);

      const token = getToken();
      const resp = await fetch(`/api/admin/courses/${course.id}/upload`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: form,
      });
      if (!resp.ok) {
        const raw = await resp.text();
        let parsed = raw;
        try {
          parsed = JSON.parse(raw).message ?? raw;
        } catch {
          /* 保留原始文本 */
        }
        throw new Error(parsed);
      }

      setStage("完成，跳转详情页…");
      toast.success("课程已创建，视频上传完成");
      nav(`/courses/${course.id}`, { replace: true });
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "操作失败";
      toast.error(message);
      setStage("");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Layout>
      <Breadcrumb
        items={[
          { label: "首页", to: "/" },
          { label: "课程", to: "/courses" },
          { label: "新建课程" },
        ]}
      />

      <header className="mt-2">
        <h1 className="page-title">新建课程</h1>
        <p className="page-desc">
          创建课程并上传视频。一个视频只能绑定一门课，避免重复解析覆盖。
        </p>
      </header>

      <div className="mt-5 max-w-xl space-y-4">
        <div className="card card-pad space-y-4">
          <div className="field">
            <label className="field-label" htmlFor="nc-title">
              课程标题 <span className="field-required">*</span>
            </label>
            <input
              id="nc-title"
              value={title}
              onChange={(e) => {
                setTitle(e.target.value);
                if (titleErr) setTitleErr("");
              }}
              placeholder="如：2.3.1 同步与互斥的基本概念"
              disabled={busy}
              className="input"
              aria-invalid={titleErr ? "true" : undefined}
              aria-describedby={titleErr ? "nc-title-err" : undefined}
            />
            {titleErr && <FieldError>{titleErr}</FieldError>}
          </div>

          <div className="field">
            <label className="field-label" htmlFor="nc-group">
              大课程（可选）
            </label>
            <select
              id="nc-group"
              value={groupId}
              onChange={(e) => setGroupId(e.target.value)}
              disabled={busy}
              className="select"
            >
              <option value="">未分类</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.title}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label className="field-label" htmlFor="nc-file">
              视频文件 <span className="field-required">*</span>
            </label>
            <input
              id="nc-file"
              type="file"
              accept="video/mp4,video/x-matroska,video/quicktime,video/webm"
              onChange={(e) => {
                const f = e.target.files?.[0] ?? null;
                setFile(f);
                if (fileErr) setFileErr("");
              }}
              disabled={busy}
              className="input !py-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-[var(--color-accent-soft)] file:px-3 file:py-1.5 file:text-sm file:text-[var(--color-accent)] hover:file:bg-[var(--color-muted)]"
              aria-invalid={fileErr ? "true" : undefined}
              aria-describedby={fileErr ? "nc-file-err" : "nc-file-hint"}
            />
            {fileErr && <FieldError>{fileErr}</FieldError>}
            {file && !fileErr && (
              <div className="field-hint">
                {(file.size / 1024 / 1024).toFixed(1)} MB
                {file.size > MAX_BYTES && (
                  <span className="ml-2 text-[var(--color-destructive)]">
                    超过 105MB 上限
                  </span>
                )}
              </div>
            )}
            <div id="nc-file-hint" className="field-hint">
              支持 mp4 / mkv / mov / webm，单个不超过 105MB
            </div>
          </div>

          {stage && <NoticeBox>{stage}</NoticeBox>}

          <LoadingButton
            loading={busy}
            onClick={() => void submit()}
            className="btn btn-primary btn-block min-h-[42px]"
          >
            创建并上传
          </LoadingButton>
        </div>

        <p className="text-xs muted">
          创建成功后课程状态为「待审核」，需运营或管理员审核通过才能触发解析。
        </p>
      </div>
    </Layout>
  );
}
