/**
 * 轻量 Toast（规范 §5 状态反馈 / §九 后台专属规范）。
 *
 * 为什么自建：任务硬约束禁止引入新依赖，需求只有「成功/失败提示 + 3 秒自动消失 + 可手动关闭」。
 * 用法：
 *   const toast = useToast();
 *   toast.success("已删除 3 门课程");
 *   toast.error(err.message);
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { IconAlertCircle, IconCheckCircle, IconClose, IconInfo } from "./Icons";

export type ToastType = "success" | "error" | "info";

type ToastItem = {
  id: number;
  type: ToastType;
  message: string;
};

export type ToastApi = {
  show: (type: ToastType, message: string) => void;
  success: (message: string) => void;
  error: (message: string) => void;
  info: (message: string) => void;
  dismiss: (id: number) => void;
};

/** 自动消失时长（ms）。规范要求 3 秒。 */
const TOAST_TTL = 3000;

const ToastCtx = createContext<ToastApi | null>(null);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const seq = useRef(0);
  const timers = useRef(new Map<number, number>());

  const dismiss = useCallback((id: number) => {
    const t = timers.current.get(id);
    if (t !== undefined) {
      window.clearTimeout(t);
      timers.current.delete(id);
    }
    setItems((prev) => prev.filter((i) => i.id !== id));
  }, []);

  const show = useCallback(
    (type: ToastType, message: string) => {
      const id = ++seq.current;
      setItems((prev) => {
        const next = [...prev, { id, type, message }];
        // 最多同时 4 条，超出丢最早的（同时清掉它的定时器，避免泄漏）
        while (next.length > 4) {
          const dropped = next.shift();
          if (dropped) {
            const t = timers.current.get(dropped.id);
            if (t !== undefined) {
              window.clearTimeout(t);
              timers.current.delete(dropped.id);
            }
          }
        }
        return next;
      });
      timers.current.set(
        id,
        window.setTimeout(() => dismiss(id), TOAST_TTL)
      );
    },
    [dismiss]
  );

  useEffect(() => {
    const map = timers.current;
    return () => {
      map.forEach((t) => window.clearTimeout(t));
      map.clear();
    };
  }, []);

  const api = useMemo<ToastApi>(
    () => ({
      show,
      success: (m: string) => show("success", m),
      error: (m: string) => show("error", m),
      info: (m: string) => show("info", m),
      dismiss,
    }),
    [show, dismiss]
  );

  return (
    <ToastCtx.Provider value={api}>
      {children}
      <div className="toast-viewport" aria-live="polite" aria-atomic="false">
        {items.map((t) => (
          <ToastCard key={t.id} item={t} onClose={() => dismiss(t.id)} />
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

function ToastCard({ item, onClose }: { item: ToastItem; onClose: () => void }) {
  const Icon =
    item.type === "success"
      ? IconCheckCircle
      : item.type === "error"
        ? IconAlertCircle
        : IconInfo;

  return (
    <div
      className="toast"
      data-type={item.type}
      role={item.type === "error" ? "alert" : "status"}
    >
      <span className="toast-icon" data-type={item.type}>
        <Icon size={18} />
      </span>
      <span className="toast-message">{item.message}</span>
      <button
        type="button"
        onClick={onClose}
        className="toast-close"
        aria-label="关闭提示"
      >
        <IconClose size={14} />
      </button>
    </div>
  );
}

/** 取 Toast API。必须在 <ToastProvider> 内使用。 */
export function useToast(): ToastApi {
  const api = useContext(ToastCtx);
  if (!api) {
    throw new Error("useToast 必须在 <ToastProvider> 内使用");
  }
  return api;
}
