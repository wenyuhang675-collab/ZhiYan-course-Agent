import { useCallback, useEffect, useMemo, useState } from "react";
import Layout from "../components/Layout";
import { Empty, ErrorBox, FieldError, LoadingButton } from "../components/Ui";
import { SkeletonTable } from "../components/Skeleton";
import {
  Pagination,
  SortHeader,
  compareValues,
  useSortState,
} from "../components/Table";
import { useDialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { IconLayers, IconPlusCircle } from "../components/Icons";
import { groupApi } from "../services/api";
import { can, currentRole } from "../services/auth";
import type { CourseGroup } from "../types";

type SortKey = "title" | "course_count" | "sort_order" | "updated_at";

const PAGE_SIZE = 10;

export default function GroupsPage() {
  const toast = useToast();
  const dialog = useDialog();
  const canManage = can(currentRole(), "manage_groups");

  const [groups, setGroups] = useState<CourseGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [editing, setEditing] = useState<CourseGroup | null>(null);
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  const [busy, setBusy] = useState(false);
  const [titleErr, setTitleErr] = useState("");
  const [page, setPage] = useState(1);
  const [size, setSize] = useState(PAGE_SIZE);
  const { sort, toggle } = useSortState<SortKey>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setGroups(await groupApi.list());
      setErr("");
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "加载失败";
      setErr(message);
      toast.error(message);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const sorted = useMemo(() => {
    const list = [...groups];
    if (!sort) return list;
    const { key, dir } = sort;
    const pick = (g: CourseGroup): string | number | null => {
      switch (key) {
        case "title":
          return g.title;
        case "course_count":
          return g.course_count ?? 0;
        case "sort_order":
          return g.sort_order;
        case "updated_at":
          return g.updated_at ? new Date(g.updated_at).getTime() : null;
        default:
          return null;
      }
    };
    list.sort((a, b) => {
      const r = compareValues(pick(a), pick(b));
      return dir === "asc" ? r : -r;
    });
    return list;
  }, [groups, sort]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / size));
  const currentPage = Math.min(page, totalPages);
  const rows = useMemo(
    () => sorted.slice((currentPage - 1) * size, currentPage * size),
    [sorted, currentPage, size]
  );

  function startCreate() {
    setEditing(null);
    setTitle("");
    setDesc("");
    setTitleErr("");
  }

  function startEdit(g: CourseGroup) {
    setEditing(g);
    setTitle(g.title);
    setDesc(g.description ?? "");
    setTitleErr("");
  }

  async function save() {
    if (!title.trim()) {
      setTitleErr("标题不能为空");
      return;
    }
    setTitleErr("");
    setBusy(true);
    try {
      if (editing) {
        await groupApi.update(editing.id, {
          title: title.trim(),
          description: desc,
        });
        toast.success("大课程已更新");
      } else {
        await groupApi.create({ title: title.trim(), description: desc });
        toast.success("大课程已创建");
      }
      startCreate();
      await reload();
    } catch (ex) {
      toast.error(ex instanceof Error ? ex.message : "保存失败");
    } finally {
      setBusy(false);
    }
  }

  async function remove(g: CourseGroup) {
    const count = g.course_count ?? 0;
    const ok = await dialog.confirm({
      title: "删除大课程",
      message: (
        <>
          确定删除大课程「<b>{g.title}</b>」？
          {count > 0 ? (
            <>
              <br />
              该大课程下还有 <b>{count}</b> 门课程，删除会被后端拒绝 —— 请先把课程移出。
            </>
          ) : (
            <>只删分类本身，不影响已有课程数据。</>
          )}
        </>
      ),
      confirmText: "删除",
      danger: true,
    });
    if (!ok) return;
    try {
      await groupApi.remove(g.id);
      toast.success(`已删除「${g.title}」`);
      await reload();
    } catch (ex) {
      toast.error(ex instanceof Error ? ex.message : "删除失败");
    }
  }

  return (
    <Layout>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="page-title">大课程</h1>
          <p className="page-desc">
            只做分类，不承载业务语义。课程归属到这里便于分组浏览。
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={startCreate}>
          <IconPlusCircle size={16} />
          新建大课程
        </button>
      </div>

      {err && (
        <div className="mt-4">
          <ErrorBox message={err} />
        </div>
      )}

      {canManage && (
        <section className="card card-pad mt-5" aria-label="大课程表单">
          <h2 className="section-title">
            {editing ? `编辑：${editing.title}` : "新建大课程"}
          </h2>
          <div className="mt-3 flex flex-wrap items-start gap-3">
            <div className="field min-w-[200px] flex-1">
              <label className="field-label" htmlFor="group-title">
                标题 <span className="field-required">*</span>
              </label>
              <input
                id="group-title"
                value={title}
                onChange={(e) => {
                  setTitle(e.target.value);
                  if (titleErr) setTitleErr("");
                }}
                placeholder="如：操作系统"
                className="input"
                aria-invalid={titleErr ? "true" : undefined}
                aria-describedby={titleErr ? "group-title-err" : undefined}
              />
              {titleErr && <FieldError>{titleErr}</FieldError>}
            </div>
            <div className="field min-w-[240px] flex-[2]">
              <label className="field-label" htmlFor="group-desc">
                描述（可选）
              </label>
              <input
                id="group-desc"
                value={desc}
                onChange={(e) => setDesc(e.target.value)}
                placeholder="一句话说明"
                className="input"
              />
            </div>
            <LoadingButton
              loading={busy}
              onClick={() => void save()}
              className="btn btn-primary mt-[22px] min-w-[84px]"
            >
              保存
            </LoadingButton>
            {editing && (
              <button
                type="button"
                onClick={startCreate}
                className="btn btn-secondary mt-[22px]"
              >
                取消
              </button>
            )}
          </div>
        </section>
      )}

      <div className="mt-5 space-y-3">
        {loading ? (
          <SkeletonTable rows={5} cols={5} />
        ) : groups.length === 0 ? (
          <Empty
            icon={<IconLayers size={26} />}
            text="还没有大课程"
            hint="大课程是课程的分组（如「操作系统」），先建分组再挂课程"
            action={
              canManage ? (
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={startCreate}
                >
                  <IconPlusCircle size={16} />
                  新建大课程
                </button>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">大课程列表，可排序</caption>
                <thead>
                  <tr>
                    <SortHeader
                      label="标题"
                      field="title"
                      sort={sort}
                      onSort={toggle}
                    />
                    <th scope="col">描述</th>
                    <SortHeader
                      label="课程数"
                      field="course_count"
                      sort={sort}
                      onSort={toggle}
                    />
                    <SortHeader
                      label="排序"
                      field="sort_order"
                      sort={sort}
                      onSort={toggle}
                    />
                    <th scope="col" className="w-32">
                      操作
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((g) => (
                    <tr key={g.id}>
                      <td className="font-medium">{g.title}</td>
                      <td>{g.description || "—"}</td>
                      <td className="tabular-nums">{g.course_count ?? 0}</td>
                      <td className="tabular-nums muted">{g.sort_order}</td>
                      <td>
                        {canManage ? (
                          <>
                            <button
                              type="button"
                              onClick={() => startEdit(g)}
                              className="text-link text-sm"
                            >
                              编辑
                            </button>
                            <button
                              type="button"
                              onClick={() => remove(g)}
                              className="ml-3 text-sm text-[var(--color-destructive)] hover:underline"
                            >
                              删除
                            </button>
                          </>
                        ) : (
                          <span className="text-xs muted">仅管理员可操作</span>
                        )}
                      </td>
                    </tr>
                  ))}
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
