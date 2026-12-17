export type ApiDetail = { code: string; message: string; fields?: Record<string, string>; [k: string]: unknown };

export class ApiError extends Error {
  constructor(public status: number, public detail: ApiDetail) {
    super(detail.message);
  }
  get code() {
    return this.detail.code;
  }
}

const TOKEN_KEY = "mnemia.token";
export const tokenStore = {
  get: () => {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set: (t: string) => { try { localStorage.setItem(TOKEN_KEY, t); } catch { /* stockage indisponible */ } },
  clear: () => { try { localStorage.removeItem(TOKEN_KEY); } catch { /* idem */ } },
};

let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: (() => void) | null) => { onUnauthorized = fn; };

export async function api<T>(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}): Promise<T> {
  const { json, auth = true, headers, ...rest } = init;
  const h = new Headers(headers);
  if (json !== undefined) h.set("Content-Type", "application/json");
  const token = import.meta.env.VITE_AUTH_V1 === "true" ? null : tokenStore.get();
  if (auth && token) h.set("Authorization", `Bearer ${token}`);

  let res: Response;
  try {
    res = await fetch(`/api${path}`, { ...rest, headers: h, body: json !== undefined ? JSON.stringify(json) : rest.body });
  } catch {
    throw new ApiError(0, { code: "network", message: "Connexion perdue. Vérifiez votre connexion internet puis réessayez." });
  }
  if (res.status === 204) return undefined as T;
  let body: unknown = null;
  try { body = await res.json(); } catch { /* corps vide ou non JSON */ }
  if (!res.ok) {
    const d = (body as { detail?: ApiDetail } | null)?.detail;
    const detail: ApiDetail = d && typeof d === "object" && "code" in d ? d : { code: "server_error", message: "Une erreur est survenue. Réessayez dans un instant." };
    if (res.status === 401 && ((auth && ["session_expired", "not_authenticated"].includes(detail.code)) || (path.startsWith("/v1/") && path !== "/v1/auth/login"))) onUnauthorized?.();
    throw new ApiError(res.status, detail);
  }
  return body as T;
}
