import { api, ApiError, renameFields } from "./client";

export type Profile = "etudiant" | "enseignant";
export type Role = "etudiant" | "enseignant" | "personnel" | "admin";
export type User = { id: number | string; full_name: string; email: string; profile: Profile; identifier: string; roles: Role[]; status: string };

export type RegisterPayload = {
  profile: Profile; full_name: string; email: string; identifier: string; password: string; password_confirm: string;
};

/** Les écrans ont un seul champ « identifiant » ; le backend a `matricule` (étudiant) et `grade` (enseignant). */
export const identifierField = (profile: Profile) => (profile === "etudiant" ? "matricule" : "grade");
export const IDENTIFIER_ERRORS = { matricule: "identifier", grade: "identifier" };

/** Comptes : /api/v1/auth. La connexion et la session sont dans `v1.ts` (sessionUser). */
export const authApi = {
  register: ({ profile, identifier, full_name, email, password }: RegisterPayload) =>
    api<{ email: string }>("/v1/auth/register", {
      method: "POST",
      json: {
        profile_type: profile === "etudiant" ? "student" : "teacher",
        full_name, email, password, [identifierField(profile)]: identifier,
      },
    }).catch((err) => { throw renameFields(err, IDENTIFIER_ERRORS); }),

  confirm: async (token: string): Promise<{ email: string; profile: Profile; status: string }> => {
    try {
      const r = await api<{ email: string; account_status: string }>("/v1/auth/email/confirm", { method: "POST", json: { token } });
      // Le backend ne dit pas si le compte est étudiant ou enseignant : profileLabel affiche alors « Compte ».
      return { email: r.email, status: r.account_status, profile: undefined as unknown as Profile };
    } catch (err) {
      // Même réponse 400 pour un lien expiré ou invalide : on propose dans les deux cas de renvoyer un lien.
      if (err instanceof ApiError && err.status === 400) throw new ApiError(400, { ...err.detail, code: "token_expired" });
      throw err;
    }
  },

  resend: (email: string) => api<{ message: string }>("/v1/auth/email/resend-confirmation", { method: "POST", json: { email } }),
};
