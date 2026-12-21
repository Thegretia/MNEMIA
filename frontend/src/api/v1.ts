import { api, ApiError, csrfToken } from "./client";
import type { Role, User } from "./auth";

/** Le backend utilise toujours un cookie HttpOnly : l'ancien mode à jeton Bearer n'existe plus. */
export const cookieSession: boolean = true;

export async function v1<T>(path: string, method = "GET", json?: unknown): Promise<T> {
  if (method !== "GET" && path !== "/auth/login" && !csrfToken()) {
    throw new ApiError(403, { code: "csrf", message: "Session à renouveler. Reconnectez-vous." });
  }
  return api<T>("/v1" + path, { method, json });
}

export type SessionUser = Pick<User, "full_name" | "roles">;
type Session = { id: string; full_name: string; email: string; roles: string[]; account_status: string };
const roleMap = new Map<string, Role>([
  ["administrator", "admin"],
  ["super_admin", "admin"],
  ["admin_staff", "personnel"],
  ["student", "etudiant"],
  ["teacher", "enseignant"],
]);

/** Codes de rôle du backend (`admin_staff`…) vers les rôles des écrans (`personnel`…). */
export const rolesFromCodes = (codes: string[]): Role[] =>
  [...new Set(codes.map((code) => roleMap.get(code)).filter((r): r is Role => !!r))];

export async function sessionUser(credentials?: { email: string; password: string }): Promise<SessionUser> {
  const data = credentials ? await v1<Session>("/auth/login", "POST", credentials) : await v1<Session>("/auth/me");
  return { full_name: data.full_name, roles: rolesFromCodes(data.roles) };
}
