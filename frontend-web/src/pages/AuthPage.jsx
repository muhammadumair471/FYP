import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Package,
  Truck,
  ArrowLeft,
} from "lucide-react";
import Brand from "../components/Brand";
import { useSession } from "../hooks/useSession";
import { register, signIn } from "../services/api";

export default function AuthPage({ signup = false }) {
  const { state } = useLocation();
  const { user, message } = useSession();
  const [visible, show] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  if (user) {
    const from = /^\/(dashboard|profile|demo\/activity)(\/|$)/.test(state?.from)
      ? state.from
      : "/dashboard";
    return (
      <Navigate
        replace
        to={state?.demo ? "/loads" : from}
        state={state?.demo ? { demo: state.demo } : null}
      />
    );
  }
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    const data = Object.fromEntries(new FormData(e.currentTarget));
    data.email = data.email.trim();
    if (
      signup &&
      (data.password.trim().length < 12 || new Set(data.password).size < 4)
    ) {
      setError("Use at least 12 characters with 4 different characters.");
      return;
    }
    setBusy(true);
    setError("");
    let registered = false;
    try {
      if (signup) {
        await register(data);
        registered = true;
      }
      await signIn({ email: data.email, password: data.password });
    } catch (err) {
      const status = err.response?.status;
      setError(
        registered
          ? "Account created. Please use the log in link below."
          : {
              401: "Email or password is incorrect.",
              403: "This website is not authorized to sign in.",
              409: "This email is already registered. Try logging in.",
              422: "Check your details and use a valid email address.",
              429: "Too many attempts. Please wait and try again.",
            }[status] || "The service is unavailable. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-page">
      <section className="auth-side">
        <div className="between">
          <Brand />
          <Link to="/" className="back">
            <ArrowLeft /> Home
          </Link>
        </div>
        <form className="auth-form" onSubmit={submit} aria-busy={busy}>
          <p className="eyebrow">Dispatch AI · Pakistan</p>
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p>
            {signup
              ? "Choose your first role. You can use one account for multiple roles."
              : "Log in to access your freight workspace."}
          </p>
          {(error || message) && (
            <div className="auth-warning" role="alert">
              {error || message}
            </div>
          )}
          {signup && (
            <>
              <fieldset disabled={busy}>
                <legend>Start as</legend>
                <div className="role-choice">
                  {[
                    [Package, "Customer"],
                    [Truck, "Transporter"],
                  ].map(([Icon, name]) => (
                    <label key={name}>
                      <input
                        type="radio"
                        name="initial_role"
                        value={name.toLowerCase()}
                        defaultChecked={
                          name ===
                          (state?.demo && state.demo !== "post"
                            ? "Transporter"
                            : "Customer")
                        }
                      />
                      <Icon />
                      {name}
                    </label>
                  ))}
                </div>
              </fieldset>
              <label>
                Full name
                <input
                  required
                  autoComplete="name"
                  name="full_name"
                  maxLength={120}
                  placeholder="Your full name"
                  pattern={String.raw`.*\S.*`}
                  disabled={busy}
                />
              </label>
            </>
          )}
          <label>
            Email address
            <input
              required
              name="email"
              type="email"
              autoComplete="username"
              maxLength={254}
              placeholder="you@example.com"
              disabled={busy}
            />
          </label>
          <div>
            <label htmlFor="password">Password</label>
            <div className="password">
              <input
                required
                id="password"
                name="password"
                type={visible ? "text" : "password"}
                minLength={signup ? 12 : 1}
                maxLength={128}
                autoComplete={signup ? "new-password" : "current-password"}
                placeholder={
                  signup ? "Create a passphrase" : "Enter your password"
                }
                disabled={busy}
              />
              <button
                type="button"
                aria-label={visible ? "Hide password" : "Show password"}
                onClick={() => show(!visible)}
              >
                {visible ? <EyeOff /> : <Eye />}
              </button>
            </div>
            {signup && (
              <small>
                12–128 characters, with at least 4 different characters.
              </small>
            )}
          </div>
          <button className="btn" disabled={busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Log in"}
            <ArrowRight />
          </button>
          <p className="switch-auth">
            {signup ? "Already registered? " : "New to Dispatch AI? "}
            <Link state={state} to={signup ? "/login" : "/register"}>
              {signup ? "Log in" : "Create an account"}
            </Link>
          </p>
        </form>
      </section>
      <aside
        className="auth-photo"
        aria-label="Decorated freight truck on a mountain highway"
      >
        <div className="tag">
          <i />
          Pakistan’s freight marketplace
        </div>
        <p>
          Move freight
          <br />
          across <span>Pakistan.</span>
        </p>
      </aside>
    </main>
  );
}
