import type { Profile } from "../api/auth";
import type { PasswordChange } from "../api/profile";
import { passwordProblem } from "./passwordRules.ts";

export type ProfileValues = { full_name: string; identifier: string };
export type ProfileErrors = Partial<Record<keyof ProfileValues, string>>;
export type PasswordErrors = Partial<Record<keyof PasswordChange, string>>;

/** Mêmes bornes que l'inscription (RegisterIn : 2 à 120 caractères pour le nom, 2 à 60 pour l'identifiant). */
export function validateProfile(v: ProfileValues, profile: Profile): ProfileErrors {
  const e: ProfileErrors = {};
  const name = v.full_name.trim();
  const ident = v.identifier.trim();
  if (name.length < 2) e.full_name = "Saisissez votre nom complet.";
  else if (name.length > 120) e.full_name = "120 caractères au maximum.";
  if (ident.length < 2) e.identifier = profile === "etudiant" ? "Saisissez votre matricule." : "Saisissez votre grade.";
  else if (ident.length > 60) e.identifier = "60 caractères au maximum.";
  return e;
}

export function validatePassword(v: PasswordChange): PasswordErrors {
  const e: PasswordErrors = {};
  if (!v.current_password) e.current_password = "Saisissez votre mot de passe actuel.";
  const p = passwordProblem(v.new_password);
  if (!v.new_password) e.new_password = "Saisissez un nouveau mot de passe.";
  else if (p) e.new_password = p;
  else if (v.new_password === v.current_password) e.new_password = "Le nouveau mot de passe doit être différent de l'actuel.";
  if (v.new_password_confirm !== v.new_password) e.new_password_confirm = "Les mots de passe ne correspondent pas.";
  return e;
}

/** Ne garde que les champs réellement modifiés (le PATCH n'envoie rien d'autre). */
export function changedFields(initial: ProfileValues, current: ProfileValues): Partial<ProfileValues> {
  const out: Partial<ProfileValues> = {};
  (Object.keys(current) as (keyof ProfileValues)[]).forEach((k) => {
    const v = current[k].trim().replace(/\s+/g, " ");
    if (v !== initial[k]) out[k] = v;
  });
  return out;
}
