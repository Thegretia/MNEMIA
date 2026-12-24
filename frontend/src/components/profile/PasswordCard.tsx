import { useState, type ChangeEvent, type FormEvent } from "react";
import { ApiError } from "../../api/client";
import { profileApi, type PasswordChange } from "../../api/profile";
import { isNotImplemented, isServerFeatureAvailable } from "../../api/serverFeatures";
import { validatePassword, type PasswordErrors } from "../../utils/profileValidation";
import { Field } from "../Field";
import { IconKey, IconLoader } from "../Icon";
import { StatusAlert, type AlertKind } from "../StatusAlert";

const EMPTY: PasswordChange = { current_password: "", new_password: "", new_password_confirm: "" };

/**
 * Carte « Mot de passe ». Les valeurs ne sont jamais journalisées ni stockées (état local uniquement),
 * et sont effacées après une confirmation du serveur.
 */
export function PasswordCard() {
  const canChange = isServerFeatureAvailable("passwordChange");
  const [values, setValues] = useState<PasswordChange>(EMPTY);
  const [errors, setErrors] = useState<PasswordErrors>({});
  const [feedback, setFeedback] = useState<{ kind: AlertKind; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const set = (k: keyof PasswordChange) => (e: ChangeEvent<HTMLInputElement>) => {
    setValues((s) => ({ ...s, [k]: e.target.value }));
    if (errors[k]) setErrors((s) => ({ ...s, [k]: undefined }));
    setFeedback(null);
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy || !canChange) return;
    setFeedback(null);
    const errs = validatePassword(values);
    setErrors(errs);
    if (Object.keys(errs).length) {
      // Après l'affichage des erreurs : le champ fautif n'est marqué aria-invalid qu'une fois le rendu validé.
      requestAnimationFrame(() => document.querySelector<HTMLElement>(".password-form [aria-invalid='true']")?.focus());
      return;
    }
    setBusy(true);
    try {
      await profileApi.changePassword(values);
      setValues(EMPTY);
      setFeedback({ kind: "ok", text: "Votre mot de passe a été modifié." });
    } catch (err) {
      if (isNotImplemented(err)) setFeedback({ kind: "warn", text: (err as ApiError).message });
      else if (err instanceof ApiError && err.code === "invalid_current_password") {
        setErrors({ current_password: err.message });
      } else if (err instanceof ApiError && err.status === 422 && err.detail.fields) {
        setErrors(err.detail.fields as PasswordErrors);
        setFeedback({ kind: "error", text: err.message });
      } else setFeedback({ kind: "error", text: err instanceof ApiError ? err.message : "Une erreur est survenue. Réessayez." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card profile-card" aria-labelledby="profil-mdp-titre">
      <form className="form password-form" onSubmit={submit} noValidate>
        <h3 id="profil-mdp-titre" className="profile-sec">Mot de passe</h3>
        {!canChange && (
          <StatusAlert kind="warn" id="mdp-indispo">
            Le changement de mot de passe n'est pas encore disponible côté serveur. Aucune modification ne peut être enregistrée pour le moment.
          </StatusAlert>
        )}
        <Field label="Mot de passe actuel" type="password" autoComplete="current-password" value={values.current_password}
          onChange={set("current_password")} error={errors.current_password} disabled={!canChange} required />
        <Field label="Nouveau mot de passe" type="password" autoComplete="new-password" value={values.new_password}
          onChange={set("new_password")} error={errors.new_password} disabled={!canChange} required
          hint="10 caractères au minimum, avec au moins une lettre et un chiffre." />
        <Field label="Confirmer le nouveau mot de passe" type="password" autoComplete="new-password" value={values.new_password_confirm}
          onChange={set("new_password_confirm")} error={errors.new_password_confirm} disabled={!canChange} required />
        {feedback && <StatusAlert kind={feedback.kind}>{feedback.text}</StatusAlert>}
        <div className="profile-actions">
          <button type="submit" className="btn btn--outline btn--fit profile-btn" disabled={busy || !canChange}
            aria-describedby={!canChange ? "mdp-indispo" : undefined}>
            {busy ? <IconLoader size={18} className="spin" aria-hidden /> : <IconKey size={18} aria-hidden />} Changer le mot de passe
          </button>
        </div>
      </form>
    </section>
  );
}
