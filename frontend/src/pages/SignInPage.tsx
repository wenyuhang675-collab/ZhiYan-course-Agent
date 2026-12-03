import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useSignInMutation } from "../services/authApi";
import { inputClass, btnPrimary, Spinner } from "../shared/ui";
import { AlertIcon } from "../shared/icons";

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
    <div className="mx-auto w-full max-w-md rounded-xl border border-border bg-card p-6 sm:p-8">
      <h1 className="text-2xl font-semibold text-foreground">登录账户</h1>
      <p className="mt-2 text-sm text-muted-foreground">欢迎回来，继续你的学习旅程。</p>

      <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
        <div>
          <label htmlFor="signin-email" className="block text-sm font-medium text-foreground">
            邮箱
          </label>
          <input
            id="signin-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            aria-invalid={!!error}
            aria-describedby={error ? "signin-error" : undefined}
            value={form.email}
            onChange={(event) => setForm((prev) => ({ ...prev, email: event.target.value }))}
            className={`${inputClass} mt-1.5`}
          />
        </div>

        <div>
          <label htmlFor="signin-password" className="block text-sm font-medium text-foreground">
            密码
          </label>
          <input
            id="signin-password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            aria-invalid={!!error}
            aria-describedby={error ? "signin-error" : undefined}
            value={form.password}
            onChange={(event) => setForm((prev) => ({ ...prev, password: event.target.value }))}
            className={`${inputClass} mt-1.5`}
          />
        </div>

        {/* 错误就近显示在字段下方，而不是只在顶部（规范 §6） */}
        {error && (
          <p
            id="signin-error"
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive"
          >
            <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>登录失败，请检查邮箱与密码后重试。</span>
          </p>
        )}

        <button type="submit" disabled={isLoading} className={`${btnPrimary} w-full`}>
          {isLoading ? (
            <>
              <Spinner className="h-4 w-4" />
              登录中
            </>
          ) : (
            "登录"
          )}
        </button>
      </form>

      <p className="mt-4 text-center text-sm text-muted-foreground">
        还没有账号？{" "}
        <Link
          to="/signup"
          className="font-medium text-accent transition-colors duration-fast hover:text-accent-hover"
        >
          去注册
        </Link>
      </p>
    </div>
  );
};

export default SignInPage;
