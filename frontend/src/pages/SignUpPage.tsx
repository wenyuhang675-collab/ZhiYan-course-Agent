import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useSignUpMutation } from "../services/authApi";
import { AlertIcon } from "../shared/icons";
import { Spinner, btnPrimary, inputClass } from "../shared/ui";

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
    <div className="mx-auto w-full max-w-md rounded-xl border border-border bg-card p-6 sm:p-8">
      <h1 className="text-2xl font-semibold text-foreground">注册新账号</h1>
      <p className="mt-2 text-sm text-muted-foreground">开始你的学习之旅。</p>

      <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
        <div>
          <label htmlFor="signup-nickname" className="block text-sm font-medium text-foreground">
            昵称 <span className="font-normal text-muted-foreground">（选填）</span>
          </label>
          <input
            id="signup-nickname"
            name="nickname"
            type="text"
            autoComplete="nickname"
            value={form.nickname}
            onChange={(event) => setForm((prev) => ({ ...prev, nickname: event.target.value }))}
            className={`${inputClass} mt-1.5`}
          />
        </div>

        <div>
          <label htmlFor="signup-email" className="block text-sm font-medium text-foreground">
            邮箱
          </label>
          <input
            id="signup-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            aria-invalid={!!error}
            aria-describedby={error ? "signup-error" : undefined}
            value={form.email}
            onChange={(event) => setForm((prev) => ({ ...prev, email: event.target.value }))}
            className={`${inputClass} mt-1.5`}
          />
        </div>

        <div>
          <label htmlFor="signup-password" className="block text-sm font-medium text-foreground">
            密码
          </label>
          <input
            id="signup-password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            aria-invalid={!!error}
            aria-describedby={error ? "signup-error" : undefined}
            value={form.password}
            onChange={(event) => setForm((prev) => ({ ...prev, password: event.target.value }))}
            className={`${inputClass} mt-1.5`}
          />
        </div>

        {error && (
          <p
            id="signup-error"
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive"
          >
            <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>注册失败，请检查填写内容后重试。</span>
          </p>
        )}

        <button type="submit" disabled={isLoading} className={`${btnPrimary} w-full`}>
          {isLoading ? (
            <>
              <Spinner className="h-4 w-4" />
              注册中
            </>
          ) : (
            "注册"
          )}
        </button>
      </form>

      <p className="mt-4 text-center text-sm text-muted-foreground">
        已有账号？{" "}
        <Link
          to="/signin"
          className="font-medium text-accent transition-colors duration-fast hover:text-accent-hover"
        >
          去登录
        </Link>
      </p>
    </div>
  );
};

export default SignUpPage;
