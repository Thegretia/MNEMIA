import { useState, type FormEvent } from "react";
import { ArrowLeft } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { authApi } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { Field } from "../components/Field";
import { IconAlert, IconLoader, IconLogin } from "../components/Icon";
import { PublicLayout } from "../components/PublicLayout";

type Problem =
  | { kind: "invalid"; remaining: number }
  | { kind: "unconfirmed"; email: string }
  | { kind: "other"; message: string };

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const state = loc.state as { from?: string; message?: string } | null;
  const from = state?.from ?? "/catalogue";
  // Message laissé par l'écran précédent (ex. : « Mot de passe modifié. Vous pouvez vous connecter. »).
  const notice = state?.message;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  const [resent, setResent] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setProblem(null);
    setResent(false);
    try {
      await login(email.trim(), password);
      nav(from, { replace: true });
    } catch (err) {
      if (!(err instanceof ApiError)) return setProblem({ kind: "other", message: "Une erreur est survenue." });
      const d = err.detail;
      // Le serveur répond 401 sans détail (identifiants faux, compte non activé ou inconnu) : même message dans tous les cas.
      if (err.code === "invalid_credentials" || err.status === 401) setProblem({ kind: "invalid", remaining: Number(d.remaining_attempts ?? 0) });
      else if (err.code === "account_locked") nav("/compte-bloque", { replace: true, state: { minutes: Math.max(1, Math.ceil(Number(d.retry_after_seconds ?? 900) / 60)), max: d.max_attempts } });
      else if (err.code === "account_pending") nav("/compte-en-attente", { replace: true, state: { email: d.email, profile: d.profile } });
      else if (err.code === "email_not_confirmed") setProblem({ kind: "unconfirmed", email: String(d.email ?? email) });
      else if (err.status === 422) setProblem({ kind: "other", message: "Saisissez une adresse électronique valide et votre mot de passe." });
      else setProblem({ kind: "other", message: err.message });
    } finally {
      setBusy(false);
    }
  }

  const invalid = problem?.kind === "invalid";
  return (
    <PublicLayout>
      <section className="card">
        <Link to="/" className="auth-back" aria-label="Retour à l’accueil"><ArrowLeft size={18} aria-hidden="true" /> Retour</Link>
        <h1>Connexion</h1>
        <p className="card__lead">Accédez au catalogue avec votre compte.</p>

        <form className="form" onSubmit={submit} noValidate>
          {notice && !problem && (
            <div className="alert alert--ok" role="status"><div>{notice}</div></div>
          )}
          {problem && (
            <div className={`alert ${problem.kind === "unconfirmed" ? "alert--warn" : "alert--error"}`} role="alert">
              <IconAlert size={22} />
              <div>
                {problem.kind === "invalid" && (
                  <>Adresse ou mot de passe incorrect, ou compte pas encore activé.{" "}
                    {problem.remaining > 0 && <>Encore {problem.remaining} essai{problem.remaining > 1 ? "s" : ""} avant un blocage temporaire du compte.</>}</>
                )}
                {problem.kind === "unconfirmed" && (
                  <>Votre adresse n'est pas encore confirmée. Ouvrez le lien reçu par e-mail.{" "}
                    {resent ? <strong>Nouveau lien envoyé.</strong> : (
                      <button type="button" className="link link--sm" style={{ color: "inherit" }}
                        onClick={async () => { await authApi.resend(problem.email).catch(() => {}); setResent(true); }}>
                        Renvoyer le lien
                      </button>
                    )}</>
                )}
                {problem.kind === "other" && problem.message}
              </div>
            </div>
          )}

          <Field label="Adresse électronique" type="email" name="email" autoComplete="username" inputMode="email"
            value={email} onChange={(e) => setEmail(e.target.value)} required />
          <Field label="Mot de passe" type="password" name="password" autoComplete="current-password"
            value={password} onChange={(e) => setPassword(e.target.value)} required error={undefined}
            className={invalid ? "input--error" : ""}
            aside={<Link to="/mot-de-passe-oublie" className="link link--sm">Mot de passe oublié ?</Link>} />

          <button className="btn btn--primary" disabled={busy || !email || !password}>
            {busy ? <IconLoader size={20} className="spin" /> : <IconLogin size={20} />} Se connecter
          </button>
          <hr className="form-sep" />
          <p className="form-foot">Pas encore de compte ? <Link to="/inscription" className="link">Créer un compte</Link></p>
        </form>
      </section>
    </PublicLayout>
  );
}
