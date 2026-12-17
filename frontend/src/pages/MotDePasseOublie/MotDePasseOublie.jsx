import React from 'react';
import '../../styles/auth.css'
import { useState } from "react";
import { Link } from "react-router-dom";
import AuthLayout from "../../components/Auth/AuthLayout";
import { ArrowLeftIcon, CheckCircleIcon, SendIcon } from "../../components/Auth/Icons";
import { requestPasswordReset } from "../../services/authApi";
import { isEmailValid } from "../../utils/passwordRules";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  async function onSubmit(e) {
    e.preventDefault();
    setSent(false);
    if (!isEmailValid(email)) { setError("Saisissez une adresse e-mail valide."); return; }
    setError("");
    setBusy(true);
    try {
      await requestPasswordReset(email.trim());
    } catch {
      // Message neutre volontaire : ne pas révéler l'existence du compte.
    } finally {
      setSent(true);
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <section className="card card--form" aria-labelledby="t">
        <span className="chip">Étape 1</span>
        <h1 id="t" className="title">Mot de passe oublié</h1>
        <p className="text">Saisissez votre adresse : nous vous enverrons un lien de réinitialisation.</p>
        <form className="form" onSubmit={onSubmit} noValidate>
          <div className="field">
            <label htmlFor="email">Adresse électronique</label>
            <input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)}
              aria-invalid={error ? "true" : "false"} aria-describedby={error ? "email-err" : undefined} />
            {error && <p id="email-err" role="alert" className="field__err">{error}</p>}
          </div>
          <button className="btn" type="submit" disabled={busy}>
            <SendIcon />{busy ? "Envoi en cours…" : "Envoyer le lien"}
          </button>
          {sent && (
            <p className="notice notice--success" role="status">
              <CheckCircleIcon />
              <span>Si un compte existe pour cette adresse, un lien vient d'être envoyé.</span>
            </p>
          )}
          <Link className="backlink" to="/connexion"><ArrowLeftIcon />Retour à la connexion</Link>
        </form>
      </section>
    </AuthLayout>
  );
}

