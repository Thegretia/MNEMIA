// Hypothèses (à valider avec le sous-axe 2.1) :
//  POST /api/auth/confirm-email          { token }            -> 200 { email, profil } | 4xx { code }
//    (email et profil "etudiant" | "enseignant" alimentent l'écran "Compte en attente")
//  POST /api/auth/password/reset-request { email }            -> 200 (toujours, même si e-mail inconnu)
//  POST /api/auth/password/reset         { token, password }  -> 200 | 4xx { code }
// Codes d'erreur : TOKEN_EXPIRED, TOKEN_USED, TOKEN_INVALID, WEAK_PASSWORD
import * as mock from "./mockAuth";

const USE_MOCK = import.meta.env?.VITE_USE_MOCK === "true";

export class ApiError extends Error {
  constructor(code, status) { super(code); this.code = code; this.status = status; }
}

async function post(path, body) {
  let res;
  try {
    res = await fetch(path, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("NETWORK", 0);
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(data.code || "SERVER", res.status);
  }
  return res.json().catch(() => ({}));
}

export const confirmEmail = (token) => (USE_MOCK ? mock.confirmEmail(token) : post("/api/auth/confirm-email", { token }));
export const requestPasswordReset = (email) => (USE_MOCK ? mock.requestPasswordReset(email) : post("/api/auth/password/reset-request", { email }));
export const resetPassword = (token, password) => (USE_MOCK ? mock.resetPassword(token, password) : post("/api/auth/password/reset", { token, password }));
