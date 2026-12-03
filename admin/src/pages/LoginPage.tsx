import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { authApi } from "../services/api";
import { setToken } from "../services/http";
import { setCurrentRole } from "../services/auth";
import { FieldError, LoadingButton } from "../components/Ui";
import { useToast } from "../components/Toast";

export default function LoginPage() {
  const nav = useNavigate();
  const toast = useToast();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [emailErr, setEmailErr] = useState("");
  const [passwordErr, setPasswordErr] = useState("");
  const [busy, setBusy] = useState(false);

  function validate(): boolean {
    let ok = true;
    if (!email.trim()) {
      setEmailErr("请输入邮箱");
      ok = false;
    } else if (!/^\S+@\S+\.\S+$/.test(email.trim())) {
      setEmailErr("邮箱格式不正确");
      ok = false;
    }
    if (!password) {
      setPasswordErr("请输入密码");
      ok = false;
    }
    return ok;
  }

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setEmailErr("");
    setPasswordErr("");
    if (!validate()) return;

    setBusy(true);
    try {
      const r = await authApi.login(email.trim(), password);
      setToken(r.token);
      setCurrentRole(r.role ?? "EDITOR");
      toast.success("登录成功");
      nav("/", { replace: true });
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "登录失败";
      setErr(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRegister() {
    setErr("");
    setEmailErr("");
    setPasswordErr("");
    if (!validate()) return;
    if (password.length < 6) {
      setPasswordErr("密码至少 6 位");
      return;
    }

    setBusy(true);
    try {
      const r = await authApi.register(
        email.trim(),
        password,
        email.split("@")[0]
      );
      setToken(r.token);
      setCurrentRole(r.role ?? "EDITOR");
      toast.success("注册成功，默认角色为后台用户");
      nav("/", { replace: true });
    } catch (ex) {
      const message = ex instanceof Error ? ex.message : "注册失败";
      setErr(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--color-background)] px-4">
      <div className="w-full max-w-sm">
        <div className="mb-4 flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--color-accent)] text-[var(--color-on-accent)]">
            <span className="text-base font-bold">知</span>
          </div>
          <div>
            <div className="text-base font-semibold">知言后台</div>
            <div className="text-xs muted">课程与解析管理</div>
          </div>
        </div>

        <div className="card card-pad">
          <h1 className="section-title">登录</h1>
          <p className="mt-1 text-xs muted">
            新注册账号默认「后台用户」，需管理员提权才能审核或管理。
          </p>

          <form onSubmit={handleLogin} className="mt-5 space-y-4" noValidate>
            <div className="field">
              <label className="field-label" htmlFor="login-email">
                邮箱
              </label>
              <input
                id="login-email"
                type="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (emailErr) setEmailErr("");
                }}
                className="input"
                placeholder="admin@example.com"
                autoComplete="username"
                aria-invalid={emailErr ? "true" : undefined}
                aria-describedby={emailErr ? "login-email-err" : undefined}
                required
              />
              {emailErr && <FieldError>{emailErr}</FieldError>}
            </div>

            <div className="field">
              <label className="field-label" htmlFor="login-password">
                密码
              </label>
              <input
                id="login-password"
                type="password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (passwordErr) setPasswordErr("");
                }}
                className="input"
                placeholder="至少 6 位"
                autoComplete="current-password"
                aria-invalid={passwordErr ? "true" : undefined}
                aria-describedby={passwordErr ? "login-password-err" : undefined}
                required
              />
              {passwordErr && <FieldError>{passwordErr}</FieldError>}
            </div>

            {err && (
              <div
                role="alert"
                className="rounded-lg px-3 py-2 text-xs"
                style={{
                  background: "var(--color-destructive-soft)",
                  color: "var(--color-destructive-strong)",
                }}
              >
                {err}
              </div>
            )}

            <LoadingButton
              type="submit"
              loading={busy}
              className="btn btn-primary btn-block min-h-[40px]"
            >
              登录
            </LoadingButton>
          </form>

          <button
            type="button"
            onClick={handleRegister}
            disabled={busy}
            className="btn btn-secondary btn-block mt-3"
          >
            首次使用，注册账号
          </button>
        </div>
      </div>
    </div>
  );
}
