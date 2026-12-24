//  POST /api/v1/auth/password/forgot  { email }                -> 202 (toujours, même si e-mail inconnu)
//  POST /api/v1/auth/password/reset   { token, new_password }  -> 200 | 400 lien inutilisable | 422 mot de passe refusé
// Codes d'erreur donnés aux écrans : TOKEN_INVALID (invalide, expiré ou déjà utilisé), WEAK_PASSWORD, NETWORK, SERVER
// Aucun mock ici : les écrans parlent toujours au vrai serveur (en démonstration, voir api/demo.ts).
import { api, ApiError as ClientError } from "../api/client";

export class ApiError extends Error {
  code: string;
  status: number;
  constructor(code: string, status: number) { super(code); this.code = code; this.status = status; }
}

async function post(path: string, body: unknown) {
  try {
    return await api<unknown>(path, { method: "POST", json: body });
  } catch (err) {
    if (!(err instanceof ClientError)) throw new ApiError("SERVER", 0);
    if (err.status === 0) throw new ApiError("NETWORK", 0);
    const tokenFault = err.status === 400 || !!err.detail.fields?.token;
    throw new ApiError(tokenFault ? "TOKEN_INVALID" : err.status === 422 ? "WEAK_PASSWORD" : "SERVER", err.status);
  }
}

export const requestPasswordReset = (email: string) => post("/v1/auth/password/forgot", { email });
export const resetPassword = (token: string | null, password: string) =>
  post("/v1/auth/password/reset", { token, new_password: password });
