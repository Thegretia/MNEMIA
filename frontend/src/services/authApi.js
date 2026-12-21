//  POST /api/v1/auth/email/confirm    { token }                -> 200 { email, account_status, message } | 400
//  POST /api/v1/auth/password/forgot  { email }                -> 202 (toujours, même si e-mail inconnu)
//  POST /api/v1/auth/password/reset   { token, new_password }  -> 200 | 400 lien inutilisable | 422 mot de passe refusé
// Codes d'erreur donnés aux écrans : TOKEN_INVALID (invalide, expiré ou déjà utilisé), WEAK_PASSWORD, NETWORK, SERVER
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
    const { detail } = await res.json().catch(() => ({}));
    const badToken = res.status === 400 || (Array.isArray(detail) && detail.some((d) => d.loc?.includes("token")));
    throw new ApiError(badToken ? "TOKEN_INVALID" : res.status === 422 ? "WEAK_PASSWORD" : "SERVER", res.status);
  }
  return res.json().catch(() => ({}));
}

export const confirmEmail = (token) => (USE_MOCK ? mock.confirmEmail(token) : post("/api/v1/auth/email/confirm", { token }));
export const requestPasswordReset = (email) => (USE_MOCK ? mock.requestPasswordReset(email) : post("/api/v1/auth/password/forgot", { email }));
export const resetPassword = (token, password) => (USE_MOCK ? mock.resetPassword(token, password) : post("/api/v1/auth/password/reset", { token, new_password: password }));
