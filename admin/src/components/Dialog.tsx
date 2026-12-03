/**
 * 对话框：替代浏览器原生 confirm() / prompt()。
 *
 * 为什么必须替换：硬约束要求「无 alert()/confirm() 裸调用」，且原生
 * confirm 无法把「影响多少项」做成结构化展示（规范 §9.2 要求二次确认显示影响项数）。
 *
 * 用法：
 *   const { confirm, prompt } = useDialog();
 *   const ok = await confirm({ title: "批量删除", message: `将删除 ${n} 门课程` });
 *   const note = await prompt({ title: "驳回原因", required: true });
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
import { IconAlertCircle, IconClose } from "./Icons";

type ConfirmOptions = {
  title: string;
  message: React.ReactNode;
  /** 确认按钮文案，默认「确定」 */
  confirmText?: string;
  cancelText?: string;
  /** 危险操作：确认按钮用红色 */
  danger?: boolean;
};

type PromptOptions = {
  title: string;
  message?: React.ReactNode;
  label?: string;
  placeholder?: string;
  /** 是否必填（空值不允许提交） */
  required?: boolean;
  confirmText?: string;
  cancelText?: string;
  danger?: boolean;
};

type DialogRequest =
  | { kind: "confirm"; opts: ConfirmOptions; resolve: (v: boolean) => void }
  | { kind: "prompt"; opts: PromptOptions; resolve: (v: string | null) => void };

export type DialogApi = {
  confirm: (opts: ConfirmOptions) => Promise<boolean>;
  prompt: (opts: PromptOptions) => Promise<string | null>;
};

const DialogCtx = createContext<DialogApi | null>(null);

export function DialogProvider({ children }: { children: React.ReactNode }) {
  const [req, setReq] = useState<DialogRequest | null>(null);
  const queue = useRef<DialogRequest[]>([]);

  const open = useCallback((r: DialogRequest) => {
    setReq((cur) => {
      if (cur) {
        queue.current.push(r);
        return cur;
      }
      return r;
    });
  }, []);

  const settle = useCallback(
    (value: boolean | string | null) => {
      setReq((cur) => {
        if (cur) {
          if (cur.kind === "confirm") {
            (cur.resolve as (v: boolean) => void)(Boolean(value));
          } else {
            (cur.resolve as (v: string | null) => void)(
              typeof value === "string" ? value : null
            );
          }
        }
        const next = queue.current.shift() ?? null;
        return next;
      });
    },
    []
  );

  const api = useMemo<DialogApi>(
    () => ({
      confirm: (opts) =>
        new Promise<boolean>((resolve) => {
          open({ kind: "confirm", opts, resolve });
        }),
      prompt: (opts) =>
        new Promise<string | null>((resolve) => {
          open({ kind: "prompt", opts, resolve });
        }),
    }),
    [open]
  );

  return (
    <DialogCtx.Provider value={api}>
      {children}
      {req && <DialogView req={req} onSettle={settle} />}
    </DialogCtx.Provider>
  );
}

function DialogView({
  req,
  onSettle,
}: {
  req: DialogRequest;
  onSettle: (v: boolean | string | null) => void;
}) {
  const isPrompt = req.kind === "prompt";
  const opts = req.opts;
  const [text, setText] = useState("");
  const [err, setErr] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);
  const firstBtn = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (isPrompt) inputRef.current?.focus();
    else firstBtn.current?.focus();
  }, [isPrompt]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onSettle(isPrompt ? null : false);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isPrompt, onSettle]);

  function accept() {
    if (!isPrompt) {
      onSettle(true);
      return;
    }
    const value = text.trim();
    if (req.kind === "prompt" && req.opts.required && !value) {
      setErr("该项为必填");
      inputRef.current?.focus();
      return;
    }
    onSettle(value);
  }

  const titleId = "dialog-title";
  const descId = "dialog-desc";

  return (
    <div
      className="modal-overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onSettle(isPrompt ? null : false);
      }}
    >
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={opts.message ? descId : undefined}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <div className="flex items-start justify-between gap-3">
            <h2 id={titleId} className="modal-title">
              {opts.title}
            </h2>
            <button
              type="button"
              className="toast-close"
              aria-label="关闭对话框"
              onClick={() => onSettle(isPrompt ? null : false)}
            >
              <IconClose size={14} />
            </button>
          </div>
        </div>

        <div className="modal-body">
          {opts.message && <div id={descId}>{opts.message}</div>}

          {isPrompt && (
            <div className="mt-3">
              {req.kind === "prompt" && req.opts.label && (
                <label className="field-label mb-1 block" htmlFor="dialog-input">
                  {req.opts.label}
                  {req.opts.required && <span className="field-required"> *</span>}
                </label>
              )}
              <input
                id="dialog-input"
                ref={inputRef}
                className="input"
                value={text}
                placeholder={req.kind === "prompt" ? req.opts.placeholder : undefined}
                aria-invalid={err ? "true" : undefined}
                aria-describedby={err ? "dialog-input-err" : undefined}
                onChange={(e) => {
                  setText(e.target.value);
                  if (err) setErr("");
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    accept();
                  }
                }}
              />
              {err && (
                <div id="dialog-input-err" className="field-error mt-1">
                  <IconAlertCircle size={13} />
                  {err}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="modal-foot">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onSettle(isPrompt ? null : false)}
          >
            {opts.cancelText ?? "取消"}
          </button>
          <button
            type="button"
            ref={firstBtn}
            className={`btn ${opts.danger ? "btn-danger" : "btn-primary"}`}
            onClick={accept}
          >
            {opts.confirmText ?? "确定"}
          </button>
        </div>
      </div>
    </div>
  );
}

export function useDialog(): DialogApi {
  const api = useContext(DialogCtx);
  if (!api) throw new Error("useDialog 必须在 <DialogProvider> 内使用");
  return api;
}
