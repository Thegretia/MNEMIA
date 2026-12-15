import { authApi, type User } from "./auth";
import { api } from "./client";
import { callServerFeature } from "./serverFeatures";

/**
 * Service de l'interface 11 « Mon profil ».
 * - Lecture : GET /api/auth/me (route existante).
 * - Modification : PATCH /api/users/me (route du dossier de conception, À VALIDER, non implémentée).
 * - Mot de passe : POST /api/users/me/password (chemin PROPOSÉ, à remplacer par celui validé par l'axe backend).
 */

/** Champs que le contrat proposé autorise à modifier. L'adresse électronique reste en lecture seule. À VALIDER. */
export const EDITABLE_PROFILE_FIELDS = ["full_name", "identifier"] as const;
export type EditableProfileField = (typeof EDITABLE_PROFILE_FIELDS)[number];
export type ProfileUpdate = Partial<Record<EditableProfileField, string>>;

export type PasswordChange = {
  current_password: string;
  new_password: string;
  new_password_confirm: string;
};

export const PROFILE_ENDPOINTS = {
  read: "/auth/me",
  update: "/users/me",
  password: "/users/me/password",
} as const;

export const profileApi = {
  get: (): Promise<User> => authApi.me(),

  update: (patch: ProfileUpdate): Promise<User> =>
    callServerFeature("profileUpdate", () => api<User>(PROFILE_ENDPOINTS.update, { method: "PATCH", json: patch })),

  /** Les mots de passe ne sont jamais journalisés ni stockés : ils ne transitent que dans le corps de la requête. */
  changePassword: (payload: PasswordChange): Promise<void> =>
    callServerFeature("passwordChange", () => api<void>(PROFILE_ENDPOINTS.password, { method: "POST", json: payload })),
};
