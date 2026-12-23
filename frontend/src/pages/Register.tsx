import { useState, type FormEvent } from "react";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { authApi, type Profile } from "../api/auth";
import { ApiError } from "../api/client";
import { Field } from "../components/Field";
import { IconAlert, IconLoader } from "../components/Icon";
import { PublicLayout } from "../components/PublicLayout";
import { passwordProblem } from "../utils/passwordRules";

type Errors = Partial<Record<"full_name" | "email" | "identifier" | "password" | "password_confirm", string>>;

function validate(v: { full_name: string; email: string; identifier: string; password: string; password_confirm: string }, profile: Profile): Errors {
  const e: Errors = {};
  if (v.full_name.trim().length < 2) e.full_name = "Saisissez votre nom complet.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.email.trim())) e.email = "Saisissez une adresse électronique valide.";
  if (v.identifier.trim().length < 2) e.identifier = profile === "etudiant" ? "Saisissez votre matricule." : "Saisissez votre grade.";
  const problem = passwordProblem(v.password, v.email);
  if (problem) e.password = problem;
  if (v.password_confirm !== v.password) e.password_confirm = "Les mots de passe ne correspondent pas.";
  return e;
}

export default function Register() {
  const nav = useNavigate();
  const [profile, setProfile] = useState<Profile>("etudiant");
  const [v, setV] = useState({ full_name: "", email: "", identifier: "", password: "", password_confirm: "" });
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof v) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setV((s) => ({ ...s, [k]: e.target.value }));
    if (errors[k]) setErrors((s) => ({ ...s, [k]: undefined }));
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setFormError(null);
    const errs = validate(v, profile);
    setErrors(errs);
    if (Object.keys(errs).length) {
      // Après l'affichage des erreurs : le champ fautif n'est marqué aria-invalid qu'une fois le rendu validé.
      requestAnimationFrame(() => document.querySelector<HTMLElement>("[aria-invalid='true']")?.focus());
      return;
    }
    setBusy(true);
    try {
      await authApi.register({ ...v, profile, full_name: v.full_name.trim(), email: v.email.trim(), identifier: v.identifier.trim() });
      nav("/inscription/envoyee", { replace: true, state: { email: v.email.trim() } });
    } catch (err) {
      if (err instanceof ApiError && err.status === 422 && err.detail.fields) setErrors(err.detail.fields as Errors);
      else setFormError(err instanceof ApiError ? err.message : "Une erreur est survenue.");
    } finally {
      setBusy(false);
    }
  }

  const isStudent = profile === "etudiant";
  return (
    <PublicLayout>
      <section className="card">
        <Link to="/connexion" className="auth-back" aria-label="Retour à la connexion"><ArrowLeft size={18} aria-hidden="true" /> Retour</Link>
        <h1 style={{ fontSize: 26 }}>Inscription</h1>
        <p className="card__lead">Tous les champs sont obligatoires.</p>

        <form className="form" onSubmit={submit} noValidate>
          {formError && <div className="alert alert--error" role="alert"><IconAlert size={22} /><div>{formError}</div></div>}

          <fieldset style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 8 }}>
            <legend className="label" style={{ padding: 0, marginBottom: 8 }}>Je suis</legend>
            <div className="segmented" role="radiogroup">
              <input type="radio" id="p-etu" name="profile" checked={isStudent} onChange={() => setProfile("etudiant")} />
              <label htmlFor="p-etu"><span className="dot" />Étudiant</label>
              <input type="radio" id="p-ens" name="profile" checked={!isStudent} onChange={() => setProfile("enseignant")} />
              <label htmlFor="p-ens"><span className="dot" />Enseignant</label>
            </div>
          </fieldset>

          <Field label="Nom complet" autoComplete="name" value={v.full_name} onChange={set("full_name")} error={errors.full_name} required />
          <Field label="Adresse électronique" type="email" inputMode="email" autoComplete="email" value={v.email} onChange={set("email")} error={errors.email} required />
          <Field label={isStudent ? "Matricule" : "Grade"} autoComplete="off" value={v.identifier} onChange={set("identifier")} error={errors.identifier}
            placeholder={isStudent ? "" : "Ex. : Chargé de cours"}
            hint={isStudent ? "Enseignant : indiquez votre grade à la place du matricule." : "Étudiant : indiquez votre matricule à la place du grade."} required />

          <div className="grid-2">
            <Field label="Mot de passe" type="password" autoComplete="new-password" value={v.password} onChange={set("password")} error={errors.password} required />
            <Field label="Confirmation" type="password" autoComplete="new-password" value={v.password_confirm} onChange={set("password_confirm")} error={errors.password_confirm} required />
          </div>

          <button className="btn btn--primary" disabled={busy}>
            {busy && <IconLoader size={20} className="spin" />} Créer mon compte
          </button>
          <p className="form-foot">Déjà inscrit ? <Link to="/connexion" className="link">Se connecter</Link></p>
        </form>
      </section>
    </PublicLayout>
  );
}
