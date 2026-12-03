import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useSignUpMutation } from "../services/authApi";

const SignUpPage = () => {
  const [form, setForm] = useState({ email: "", password: "", nickname: "" });
  const [signUp, { isLoading, error }] = useSignUpMutation();
  const navigate = useNavigate();

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const result = await signUp(form);
    if ("data" in result) {
      navigate("/learning");
    }
  };

  return (
    <div className="mx-auto w-full max-w-md rounded-3xl bg-white p-6 shadow-soft sm:p-8">
      <h1 className="text-2xl font-semibold text-slate-900">注册新账号</h1>
      <p className="mt-2 text-sm text-slate-500">开启数字人教学体验。</p>
      <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
        <label className="block text-sm text-slate-600">
          昵称
          <input
            type="text"
            value={form.nickname}
            onChange={(event) =>
              setForm((prev) => ({ ...prev, nickname: event.target.value }))
            }
            className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm shadow-sm focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            placeholder="选填"
          />
        </label>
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
        {error && <p className="text-sm text-red-500">注册失败，请稍后重试。</p>}
        <button
          type="submit"
          disabled={isLoading}
          className="w-full rounded-full bg-brand px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-dark disabled:bg-brand/50"
        >
          {isLoading ? "注册中..." : "注册"}
        </button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-500">
        已有账号？{" "}
        <Link to="/signin" className="text-blue-600">
          去登录
        </Link>
      </p>
    </div>
  );
};

export default SignUpPage;

