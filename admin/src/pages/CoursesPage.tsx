import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Layout from "../components/Layout";
import { Empty, ErrorBox, FieldError, LoadingButton, StatusBadge } from "../components/Ui";
import { ReviewBadge } from "../components/Badges";
import { SkeletonTable } from "../components/Skeleton";
import {
  BatchBar,
  HeaderCheckbox,
  Pagination,
  SortHeader,
  compareValues,
  useSortState,
} from "../components/Table";
import { useDialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { IconPlusCircle, IconTrash } from "../components/Icons";
import { courseApi, groupApi } from "../services/api";
import { can, currentRole } from "../services/auth";
import type { AdminCourse, CourseGroup } from "../types";

type SortKey =
  | "title"
  | "code"
  | "group_title"
  | "review_status"
  | "parse_status"
  | "nodes"
  | "created_at";

const PAGE_SIZE = 10;

export default function CoursesPage() {
  const toast = useToast();
  const dialog = useDialog();
  const role = currentRole();
  const canDelete = can(role, "delete_course");

  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [courses, setCourses] = useState<AdminCourse[]>([]);
  const [groupId, setGroupId] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const [title, setTitle] = useState("");
  const [newGroup, setNewGroup] = useState("");
  const [busy, setBusy] = useState(false);
  const [titleErr, setTitleErr] = useState("");

  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(PAGE_SIZE);
  const [deleting, setDeleting] = useState(false);
  const { sort, toggle } = useSortState<SortKey>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const [g, c] = await Promise.all([
        groupApi.list(),
        courseApi.list(groupId || undefined),
      ]);
      setGroups(g);
      setCourses(c);
      setErr("");
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "加载失败";
      setErr(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
    // toast 是稳定引用（useToast 返回 useMemo 结果），不需要进依赖
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [groupId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  // 切筛选后回到第一页，并清空选择（避免选中项不在当前列表里被误删）
  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [groupId]);

  const sorted = useMemo(() => {
    const list = [...courses];
    if (!sort) return list;
    const { key, dir } = sort;
    const pick = (c: AdminCourse): string | number | null => {
      switch (key) {
        case "title":
          return c.title;
        case "code":
          return c.code;
        case "group_title":
          return c.group_title ?? "未分类";
        case "review_status":
          return c.review_status ?? "";
        case "parse_status":
          return c.last_parse?.status ?? "";
        case "nodes":
          return c.last_parse?.node_count ?? 0;
        case "created_at":
          return c.created_at ? new Date(c.created_at).getTime() : null;
        default:
          return null;
      }
    };
    list.sort((a, b) => {
      const r = compareValues(pick(a), pick(b));
      return dir === "asc" ? r : -r;
    });
    return list;
  }, [courses, sort]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / size));
  const currentPage = Math.min(page, totalPages);
  const pageRows = useMemo(
    () => sorted.slice((currentPage - 1) * size, currentPage * size),
    [sorted, currentPage, size]
  );

  /** 只统计当前列表里存在的选中 id，避免筛选切换后误删看不见的课程 */
  const selectedInList = useMemo(
    () => courses.filter((c) => selected.has(c.id)),
    [courses, selected]
  );

  const pageIds = pageRows.map((c) => c.id);
  const allPageSelected =
    pageIds.length > 0 && pageIds.every((id) => selected.has(id));
  const somePageSelected = pageIds.some((id) => selected.has(id));

  function toggleOne(id: string, checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  function togglePage(checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const id of pageIds) {
        if (checked) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  }

  async function create() {
    if (!title.trim()) {
      setTitleErr("课程标题不能为空");
      return;
    }
    setTitleErr("");
    setBusy(true);
    try {
      await courseApi.create({
        title: title.trim(),
        group_id: newGroup || undefined,
      });
      setTitle("");
      toast.success("课程已创建");
      await reload();
    } catch (ex) {
      toast.error(ex instanceof Error ? ex.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  /** 单条删除：二次确认（弹窗里写明影响） */
  async function removeOne(c: AdminCourse) {
    const ok = await dialog.confirm({
      title: "删除课程",
      message: (
        <>
          确定删除课程「<b>{c.title}</b>」？
          <br />
          该课程的知识库数据会同步清理，且无法恢复。
        </>
      ),
      confirmText: "删除",
      danger: true,
    });
    if (!ok) return;
    try {
      await courseApi.remove(c.id);
      toast.success(`已删除「${c.title}」`);
      await reload();
    } catch (ex) {
      toast.error(ex instanceof Error ? ex.message : "删除失败");
    }
  }

  /** 批量删除：显示将影响的项数，串行删除并统计成败 */
  async function removeSelected() {
    const targets = selectedInList;
    if (targets.length === 0) return;

    const ok = await dialog.confirm({
      title: "批量删除课程",
      message: (
        <>
          将删除 <b>{targets.length}</b> 门课程，并同步清理它们对应的知识点与向量索引。
          <br />
          此操作不可恢复。
        </>
      ),
      confirmText: `删除 ${targets.length} 项`,
      danger: true,
    });
    if (!ok) return;

    setDeleting(true);
    let done = 0;
    const failures: string[] = [];
    for (const c of targets) {
      try {
        await courseApi.remove(c.id);
        done += 1;
      } catch (ex) {
        failures.push(`${c.title}：${ex instanceof Error ? ex.message : "删除失败"}`);
      }
    }
    setDeleting(false);
    setSelected(new Set());
    await reload();

    if (done > 0) toast.success(`已删除 ${done} 门课程`);
    if (failures.length > 0) {
      toast.error(`${failures.length} 项删除失败：${failures[0]}`);
    }
  }

  return (
    <Layout>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">课程</h1>
          <p className="page-desc">
            课程与视频 1:1 绑定。一个视频只能挂在一门课上，避免重复解析覆盖。
          </p>
        </div>
        <Link to="/courses/new" className="btn btn-primary">
          <IconPlusCircle size={16} />
          新建课程
        </Link>
      </div>

      {err && (
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      )}

      {/* 新建 */}
      <section className="card card-pad mt-5" aria-label="新建课程">
        <h2 className="section-title">新建课程</h2>
        <div className="mt-3 flex flex-wrap items-start gap-3">
          <div className="field min-w-[220px] flex-1">
            <label className="field-label" htmlFor="new-course-title">
              课程标题 <span className="field-required">*</span>
            </label>
            <input
              id="new-course-title"
              value={title}
              onChange={(e) => {
                setTitle(e.target.value);
                if (titleErr) setTitleErr("");
              }}
              placeholder="如：2.1.1 进程的概念、组成、特征"
              className="input"
              aria-invalid={titleErr ? "true" : undefined}
              aria-describedby={titleErr ? "new-course-title-err" : undefined}
            />
            {titleErr && <FieldError>{titleErr}</FieldError>}
          </div>
          <div className="field min-w-[180px]">
            <label className="field-label" htmlFor="new-course-group">
              大课程
            </label>
            <select
              id="new-course-group"
              value={newGroup}
              onChange={(e) => setNewGroup(e.target.value)}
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
          <LoadingButton
            loading={busy}
            onClick={() => void create()}
            className="btn btn-primary mt-[22px] min-w-[84px]"
          >
            创建
          </LoadingButton>
        </div>
      </section>

      {/* 筛选 */}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <label className="text-sm muted" htmlFor="course-group-filter">
          按大课程筛选
        </label>
        <select
          id="course-group-filter"
          value={groupId}
          onChange={(e) => setGroupId(e.target.value)}
          className="select !w-auto"
        >
          <option value="">全部</option>
          {groups.map((g) => (
            <option key={g.id} value={g.id}>
              {g.title}
            </option>
          ))}
        </select>
        <span className="text-xs muted">共 {courses.length} 门</span>
      </div>

      {/* 批量操作条 */}
      <div className="mt-3">
        <BatchBar count={selectedInList.length} onClear={() => setSelected(new Set())}>
          {canDelete ? (
            <LoadingButton
              loading={deleting}
              onClick={() => void removeSelected()}
              className="btn btn-sm btn-danger"
            >
              <span className="inline-flex items-center gap-1">
                <IconTrash size={14} />
                批量删除
              </span>
            </LoadingButton>
          ) : (
            <span className="text-xs">当前角色无删除权限（仅管理员）</span>
          )}
        </BatchBar>
      </div>

      {/* 列表 */}
      <div className="mt-3 space-y-3">
        {loading ? (
          <SkeletonTable rows={5} cols={7} />
        ) : courses.length === 0 ? (
          <Empty
            text={groupId ? "该大课程下还没有课程" : "还没有课程"}
            hint="课程是解析与知识点的载体，先创建课程再上传视频"
            action={
              <Link to="/courses/new" className="btn btn-primary">
                <IconPlusCircle size={16} />
                新建课程
              </Link>
            }
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">课程列表，可排序、可批量删除</caption>
                <thead>
                  <tr>
                    <th scope="col" className="w-12">
                      <HeaderCheckbox
                        checked={allPageSelected}
                        indeterminate={somePageSelected}
                        onChange={togglePage}
                        label="全选当前页课程"
                        disabled={pageIds.length === 0}
                      />
                    </th>
                    <SortHeader label="标题" field="title" sort={sort} onSort={toggle} />
                    <SortHeader label="code" field="code" sort={sort} onSort={toggle} />
                    <SortHeader
                      label="大课程"
                      field="group_title"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="审核状态"
                      field="review_status"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="解析状态"
                      field="parse_status"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="知识点"
                      field="nodes"
                      sort={sort}
                      onSort={toggle}
                    />
                    <th scope="col" className="w-32">
                      操作
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((c) => {
                    const checked = selected.has(c.id);
                    return (
                      <tr key={c.id} data-selected={checked || undefined}>
                        <td>
                          <input
                            type="checkbox"
                            className="checkbox"
                            checked={checked}
                            onChange={(e) => toggleOne(c.id, e.target.checked)}
                            aria-label={`选择课程 ${c.title}`}
                          />
                        </td>
                        <td>
                          <Link
                            to={`/courses/${c.id}`}
                            className="text-link font-medium"
                          >
                            {c.title}
                          </Link>
                        </td>
                        <td className="font-mono text-xs muted">{c.code}</td>
                        <td>{c.group_title ?? "未分类"}</td>
                        <td>
                          <ReviewBadge status={c.review_status} />
                        </td>
                        <td>
                          <StatusBadge status={c.last_parse?.status} />
                        </td>
                        <td className="tabular-nums">
                          {c.last_parse?.node_count ?? 0}
                        </td>
                        <td>
                          <Link to={`/courses/${c.id}`} className="text-link text-sm">
                            详情
                          </Link>
                          {canDelete && (
                            <button
                              type="button"
                              onClick={() => removeOne(c)}
                              className="ml-3 text-sm text-[var(--color-destructive)] hover:underline"
                            >
                              删除
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <Pagination
              page={currentPage}
              size={size}
              total={sorted.length}
              onPage={setPage}
              onSize={(s) => {
                setSize(s);
                setPage(1);
              }}
            />
          </>
        )}
      </div>
    </Layout>
  );
}
