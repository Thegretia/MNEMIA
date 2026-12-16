import { api } from "./client";

export type Profile = "etudiant" | "enseignant";
export type Role = "etudiant" | "enseignant" | "personnel" | "admin";
export type User = { id: number; full_name: string; email: string; profile: Profile; identifier: string; roles: Role[]; status: string };

export type RegisterPayload = {
  profile: Profile; full_name: string; email: string; identifier: string; password: string; password_confirm: string;
};

export const authApi = {
  login: (email: string, password: string) =>
    api<{ access_token: string; user: User }>("/auth/login", { method: "POST", json: { email, password }, auth: false }),
  register: (p: RegisterPayload) => api<{ email: string }>("/auth/register", { method: "POST", json: p, auth: false }),
  confirm: (token: string) =>
    api<{ email: string; profile: Profile; status: string }>("/auth/confirm-email", { method: "POST", json: { token }, auth: false }),
  resend: (email: string) => api<{ message: string }>("/auth/resend-confirmation", { method: "POST", json: { email }, auth: false }),
  me: () => api<User>("/auth/me"),
};
