import { FormEvent, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useSignInMutation } from "../services/authApi";

const SignInPage = () => {
  const [form, setForm] = useState({ email: "", password: "" });
  const [signIn, { isLoading, error }] = useSignInMutation();
  const navigate = useNavigate();

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const result = await signIn(form);
    if ("data" in result) {
      navigate("/learning");
    }
  };

  return (
    <div className="mx-auto w-full max-w-md rounded-3xl bg-white p-6 shadow-soft sm:p-8">
      <h1 className="text-2xl font-semibold text-slate-900">登录账户</h1>
      <p className="mt-2 text-sm text-slate-500">欢迎回来，继续你的学习旅程。</p>
      <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
        <label className="block text-sm text-slate-600">
          邮箱
          <input
            type="email"
            required
            value={form.email}
            onChange={(event) => setForm((prev) => ({ ...prev, email: event.target.value }))}
            className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm shadow-sm focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
          />
        </label>
        <label className="block text-sm text-slate-600">
          密码
          <input
            type="password"
            required
            value={form.password}
            onChange={(event) => setForm((prev) => ({ ...prev, password: event.target.value }))}
            className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm shadow-sm focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
          />
        </label>
        {error && (
          <p className="text-sm text-red-500">登录失败，请检查账号信息后重试。</p>
        )}
        <button
          type="submit"
          disabled={isLoading}
          className="w-full rounded-full bg-brand px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-dark disabled:bg-brand/50"
        >
          {isLoading ? "登录中..." : "登录"}
        </button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-500">
        还没有账号？{" "}
        <Link to="/signup" className="text-blue-600">
          去注册
        </Link>
      </p>
    </div>
  );
};

export default SignInPage;

