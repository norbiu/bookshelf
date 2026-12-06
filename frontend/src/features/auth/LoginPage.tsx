import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router";
import { useLogin, useMe } from "../../api/auth";
import { errorMessage } from "../../api/client";
import { ro } from "../../i18n/ro";

export function LoginPage() {
  const me = useMe();
  const login = useLogin();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (me.data) return <Navigate to={from} replace />;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    login.mutate({ username: username.trim(), password });
  };

  return (
    <main className="login">
      <form className="login__card" onSubmit={submit} noValidate>
        <div className="login__logo" aria-hidden="true">📚</div>
        <h1>{ro.login.title}</h1>
        <p className="muted">{ro.login.subtitle}</p>
        {login.isError && (
          <p className="alert alert--error" role="alert">
            {errorMessage(login.error)}
          </p>
        )}
        <div className="field">
          <label htmlFor="username">{ro.login.username}</label>
          <input
            id="username"
            autoComplete="username"
            autoCapitalize="none"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
        </div>
        <div className="field">
          <label htmlFor="password">{ro.login.password}</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>
        <button
          type="submit"
          className="button button--primary button--block"
          disabled={login.isPending || !username.trim() || !password}
        >
          {login.isPending ? ro.login.submitting : ro.login.submit}
        </button>
      </form>
    </main>
  );
}
