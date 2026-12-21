import { IDENTIFIER_ERRORS, identifierField, type User } from "./auth";
import { api, ApiError, renameFields } from "./client";
import { callServerFeature } from "./serverFeatures";
import { rolesFromCodes } from "./v1";

/**
 * Service de l'interface 11 « Mon profil » : GET et PATCH /api/v1/profile, POST /api/v1/profile/password.
 */

/** Champs modifiables. L'adresse électronique reste en lecture seule. */
export const EDITABLE_PROFILE_FIELDS = ["full_name", "identifier"] as const;
export type EditableProfileField = (typeof EDITABLE_PROFILE_FIELDS)[number];
export type ProfileUpdate = Partial<Record<EditableProfileField, string>>;

export type PasswordChange = {
  current_password: string;
  new_password: string;
  new_password_confirm: string;
};

export const PROFILE_ENDPOINTS = { profile: "/v1/profile", password: "/v1/profile/password" } as const;

type ProfileRead = {
  id: string; full_name: string; email: string; matricule: string | null; grade: string | null; account_status: string; roles: string[];
};

function toUser(p: ProfileRead): User {
  const roles = rolesFromCodes(p.roles);
  const profile = roles.includes("etudiant") ? "etudiant" : "enseignant";
  return { id: p.id, full_name: p.full_name, email: p.email, profile, identifier: p[identifierField(profile)] ?? "", roles, status: p.account_status };
}

export const profileApi = {
  get: async (): Promise<User> => toUser(await api<ProfileRead>(PROFILE_ENDPOINTS.profile)),

  update: ({ identifier, ...patch }: ProfileUpdate): Promise<User> =>
    callServerFeature("profileUpdate", async () => {
      const json: Record<string, string> = { ...patch };
      // Le type de compte décide si l'identifiant est un matricule ou un grade.
      if (identifier !== undefined) json[identifierField((await profileApi.get()).profile)] = identifier;
      try {
        return toUser(await api<ProfileRead>(PROFILE_ENDPOINTS.profile, { method: "PATCH", json }));
      } catch (err) {
        throw renameFields(err, IDENTIFIER_ERRORS);
      }
    }),

  /** Les mots de passe ne sont jamais journalisés ni stockés : ils ne transitent que dans le corps de la requête. */
  changePassword: ({ current_password, new_password }: PasswordChange): Promise<void> =>
    callServerFeature("passwordChange", async () => {
      try {
        await api(PROFILE_ENDPOINTS.password, { method: "POST", json: { current_password, new_password } });
      } catch (err) {
        if (err instanceof ApiError && err.status === 400) throw new ApiError(400, { ...err.detail, code: "invalid_current_password" });
        throw err;
      }
    }),
};
