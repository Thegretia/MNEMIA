import { useState, type ChangeEvent, type FormEvent } from "react";
import type { User } from "../../api/auth";
import { ApiError } from "../../api/client";
import { EDITABLE_PROFILE_FIELDS, profileApi } from "../../api/profile";
import { isNotImplemented, isServerFeatureAvailable } from "../../api/serverFeatures";
import { changedFields, validateProfile, type ProfileErrors, type ProfileValues } from "../../utils/profileValidation";
import { identifierLabel } from "../../utils/userLabels";
import { Field } from "../Field";
import { IconLoader } from "../Icon";
import { StatusAlert, type AlertKind } from "../StatusAlert";

type Props = { user: User; onSaved: (u: User) => void };
type Feedback = { kind: AlertKind; text: string } | null;

const fromUser = (u: User): ProfileValues => ({ full_name: u.full_name, identifier: u.identifier });

/** Formulaire « Informations » : seuls les champs autorisés par le contrat sont modifiables. */
export function ProfileForm({ user, onSaved }: Props) {
  const canSave = isServerFeatureAvailable("profileUpdate");
  const [initial, setInitial] = useState<ProfileValues>(() => fromUser(user));
  const [values, setValues] = useState<ProfileValues>(initial);
  const [errors, setErrors] = useState<ProfileErrors>({});
  const [feedback, setFeedback] = useState<Feedback>(null);
  const [busy, setBusy] = useState(false);

  const editable = (k: keyof ProfileValues) => canSave && (EDITABLE_PROFILE_FIELDS as readonly string[]).includes(k);
  const set = (k: keyof ProfileValues) => (e: ChangeEvent<HTMLInputElement>) => {
    setValues((s) => ({ ...s, [k]: e.target.value }));
    if (errors[k]) setErrors((s) => ({ ...s, [k]: undefined }));
    setFeedback(null);
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy || !canSave) return;
    setFeedback(null);
    const errs = validateProfile(values, user.profile, user.profile === "etudiant" || !!initial.identifier);
    setErrors(errs);
    if (Object.keys(errs).length) {
      // Après l'affichage des erreurs : le champ fautif n'est marqué aria-invalid qu'une fois le rendu validé.
      requestAnimationFrame(() => document.querySelector<HTMLElement>(".profile-form [aria-invalid='true']")?.focus());
      return;
    }
    const patch = changedFields(initial, values);
    if (Object.keys(patch).length === 0) {
      setFeedback({ kind: "warn", text: "Aucune modification à enregistrer." });
      return;
    }
    setBusy(true);
    try {
      const saved = await profileApi.update(patch);
      const next = fromUser(saved);
      setInitial(next);
      setValues(next);
      onSaved(saved);
      setFeedback({ kind: "ok", text: "Vos informations ont été enregistrées." });
    } catch (err) {
      // Les valeurs saisies sont conservées : aucun retour en arrière silencieux.
      if (isNotImplemented(err)) setFeedback({ kind: "warn", text: (err as ApiError).message });
      else if (err instanceof ApiError && err.status === 422 && err.detail.fields) {
        setErrors(err.detail.fields as ProfileErrors);
        setFeedback({ kind: "error", text: err.message });
      } else setFeedback({ kind: "error", text: err instanceof ApiError ? err.message : "Une erreur est survenue. Réessayez." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="form profile-form" onSubmit={submit} noValidate aria-labelledby="profil-infos-titre">
      <h3 id="profil-infos-titre" className="profile-sec">Informations</h3>
      {!canSave && (
        <StatusAlert kind="warn" id="profil-indispo">
          La modification du profil n'est pas encore disponible côté serveur. Vos informations sont affichées en lecture seule.
        </StatusAlert>
      )}
      <Field label="Nom complet" autoComplete="name" value={values.full_name} onChange={set("full_name")}
        error={errors.full_name} readOnly={!editable("full_name")} required />
      <Field label="Adresse électronique" type="email" value={user.email} readOnly
        hint={canSave ? "L'adresse électronique ne peut pas être modifiée depuis cet écran." : undefined} />
      <Field label={identifierLabel(user.profile)} autoComplete="off" value={values.identifier} onChange={set("identifier")}
        error={errors.identifier} readOnly={!editable("identifier")} required />
      {feedback && <StatusAlert kind={feedback.kind}>{feedback.text}</StatusAlert>}
      <div className="profile-actions">
        <button type="submit" className="btn btn--primary btn--fit profile-btn" disabled={busy || !canSave}
          aria-describedby={!canSave ? "profil-indispo" : undefined}>
          {busy && <IconLoader size={18} className="spin" aria-hidden />} Enregistrer
        </button>
      </div>
    </form>
  );
}
