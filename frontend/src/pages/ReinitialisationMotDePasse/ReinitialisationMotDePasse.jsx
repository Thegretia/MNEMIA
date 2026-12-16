import React from 'react';
import '../../styles/auth.css'
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import AuthLayout from "../../components/Auth/AuthLayout";
import { AlertIcon, EyeIcon, EyeOffIcon } from "../../components/Auth/Icons";
import { resetPassword } from "../../services/authApi";
import { checkPassword, isPasswordValid } from "../../utils/passwordRules";

const ERRORS = {
  TOKEN_EXPIRED: "Ce lien a expiré. Refaites une demande de réinitialisation.",
  TOKEN_USED: "Ce lien a déjà été utilisé. Refaites une demande si besoin.",
  TOKEN_INVALID: "Ce lien n'est pas valide. Refaites une demande de réinitialisation.",
  WEAK_PASSWORD: "Ce mot de passe ne respecte pas les règles requises.",
  NETWORK: "Impossible de joindre le serveur. Vérifiez votre connexion et réessayez.",
};
const LINK_ERRORS = ["TOKEN_EXPIRED", "TOKEN_USED", "TOKEN_INVALID"];

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const tokenRef = useRef(params.get("token"));
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState(tokenRef.current ? "" : "TOKEN_INVALID");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (tokenRef.current) window.history.replaceState(null, "", window.location.pathname);
  }, []);

  const rules = checkPassword(password);

  async function onSubmit(e) {
    e.preventDefault();
    const next = {};
    if (!isPasswordValid(password)) next.password = "Le mot de passe ne respecte pas les règles requises.";
    if (password !== confirm) next.confirm = "Les deux mots de passe sont différents.";
    setErrors(next);
    setApiError("");
    if (Object.keys(next).length) return;
    setBusy(true);
    try {
      await resetPassword(tokenRef.current, password);
      navigate("/connexion", { replace: true, state: { message: "Mot de passe modifié. Vous pouvez vous connecter." } });
    } catch (err) {
      setApiError(ERRORS[err.code] ? err.code : "NETWORK");
    } finally {
      setBusy(false);
    }
  }

  if (LINK_ERRORS.includes(apiError)) {
    return (
      <AuthLayout>
        <section className="card card--form" aria-labelledby="t">
          <span className="chip">Étape 2 — depuis le lien reçu</span>
          <h1 id="t" className="title">Lien inutilisable</h1>
          <p className="notice notice--error" role="alert"><AlertIcon size={20} /><span>{ERRORS[apiError]}</span></p>
          <p style={{ marginTop: "var(--space-4)" }}><Link className="btn" to="/forgot-password">Demander un nouveau lien</Link></p>
        </section>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <section className="card card--form" aria-labelledby="t">
        <span className="chip">Étape 2 — depuis le lien reçu</span>
        <h1 id="t" className="title">Nouveau mot de passe</h1>
        <p className="text">Choisissez un nouveau mot de passe pour votre compte.</p>
        <form className="form" onSubmit={onSubmit} noValidate>
          {apiError && <p className="notice notice--error" role="alert"><AlertIcon size={20} /><span>{ERRORS[apiError]}</span></p>}

          <div className="field">
            <label htmlFor="pwd">Nouveau mot de passe</label>
            <div className="field__password">
              <input id="pwd" type={showPwd ? "text" : "password"} autoComplete="new-password" value={password}
                onChange={(e) => setPassword(e.target.value)} aria-invalid={errors.password ? "true" : "false"}
                aria-describedby="pwd-rules" />
              <button type="button" className="toggle" onClick={() => setShowPwd((v) => !v)}
                aria-label={showPwd ? "Masquer le mot de passe" : "Afficher le mot de passe"}
                aria-pressed={showPwd}>
                {showPwd ? <EyeOffIcon /> : <EyeIcon />}
              </button>
            </div>
            <ul id="pwd-rules" className="rules" aria-label="Règles du mot de passe">
              {rules.map((r) => (
                <li key={r.id} className={r.ok ? "rule rule--ok" : "rule"} aria-live="polite">
                  <span className="rule__mark" aria-hidden="true">{r.ok ? "✓" : "•"}</span>
                  <span>{r.label}</span>
                  <span className="sr-only">{r.ok ? " — respectée" : " — non respectée"}</span>
                </li>
              ))}
            </ul>
            {errors.password && <p id="pwd-err" role="alert" className="field__err">{errors.password}</p>}
          </div>

          <div className="field">
            <label htmlFor="pwd2">Confirmer le mot de passe</label>
            <div className="field__password">
              <input id="pwd2" type={showConfirm ? "text" : "password"} autoComplete="new-password" value={confirm}
                onChange={(e) => setConfirm(e.target.value)} aria-invalid={errors.confirm ? "true" : "false"}
                aria-describedby={errors.confirm ? "pwd2-err" : undefined} />
              <button type="button" className="toggle" onClick={() => setShowConfirm((v) => !v)}
                aria-label={showConfirm ? "Masquer la confirmation du mot de passe" : "Afficher la confirmation du mot de passe"}
                aria-pressed={showConfirm}>
                {showConfirm ? <EyeOffIcon /> : <EyeIcon />}
              </button>
            </div>
            {errors.confirm && <p id="pwd2-err" role="alert" className="field__err">{errors.confirm}</p>}
          </div>

          <button className="btn" type="submit" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer et se connecter"}</button>
        </form>
      </section>
    </AuthLayout>
  );
}



