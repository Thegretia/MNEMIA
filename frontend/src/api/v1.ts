import { api, ApiError } from "./client";
import type { Role, User } from "./auth";

// Le backend fondation utilise un cookie HttpOnly, sans jeton Bearer côté JS.
export const cookieSession = import.meta.env.VITE_AUTH_V1 === "true";

export async function v1<T>(path: string, method = "GET", json?: unknown): Promise<T> {
  const headers = new Headers();
  if (method !== "GET" && path !== "/auth/login") {
    const csrf = document.cookie
      .split("; ")
      .find((part) => part.startsWith("mnemia_csrf="))
      ?.slice("mnemia_csrf=".length);
    if (!csrf) throw new ApiError(403, { code: "csrf", message: "Session à renouveler. Reconnectez-vous." });
    headers.set("X-CSRF-Token", csrf);
  }
  return api<T>("/v1" + path, {
    method,
    json,
    headers,
    auth: false,
    credentials: "same-origin",
    cache: "no-store",
  });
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

export async function sessionUser(credentials?: { email: string; password: string }): Promise<SessionUser> {
  const data = credentials ? await v1<Session>("/auth/login", "POST", credentials) : await v1<Session>("/auth/me");
  const roles = [...new Set(data.roles.map((code) => roleMap.get(code)).filter((r): r is Role => !!r))];
  return { full_name: data.full_name, roles };
}
