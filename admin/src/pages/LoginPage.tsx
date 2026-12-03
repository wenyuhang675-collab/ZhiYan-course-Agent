import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { authApi } from "../services/api";
import { setToken } from "../services/http";
import { setCurrentRole } from "../services/auth";

export default function LoginPage() {
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const r = await authApi.login(email.trim(), password);
      setToken(r.token);
      setCurrentRole(r.role ?? "EDITOR");
      nav("/", { replace: true });
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "登录失败");
    } finally {
      setBusy(false);
    }
  }

  async function handleRegister() {
    if (!email.trim() || password.length < 6) {
      setErr("注册需要邮箱和至少 6 位密码");
      return;
    }
    setErr("");
    setBusy(true);
    try {
      const r = await authApi.register(email.trim(), password, email.split("@")[0]);
      setToken(r.token);
      setCurrentRole(r.role ?? "EDITOR");
      nav("/", { replace: true });
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "注册失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 px-4">
      <div className="w-full max-w-sm rounded-xl bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold text-gray-900">知言后台</h1>
        <p className="mt-1 text-sm text-gray-500">课程与解析管理</p>

        <form onSubmit={handleLogin} className="mt-6 space-y-4">
          <div>
            <label className="block text-sm text-gray-700 mb-1">邮箱</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
              placeholder="admin@example.com"
              required
            />
          </div>
          <div>
            <label className="block text-sm text-gray-700 mb-1">密码</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
              placeholder="至少 6 位"
              required
            />
          </div>

          {err && (
            <div className="rounded bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-blue-600 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy ? "处理中…" : "登录"}
          </button>
        </form>

        <button
          onClick={handleRegister}
          disabled={busy}
          className="mt-3 w-full rounded-lg border border-gray-300 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-60"
        >
          首次使用，注册账号
        </button>
      </div>
    </div>
  );
}
