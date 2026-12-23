export type ApiDetail = { code: string; message: string; fields?: Record<string, string>; [k: string]: unknown };

export class ApiError extends Error {
  constructor(public status: number, public detail: ApiDetail) {
    super(detail.message);
  }
  get code() {
    return this.detail.code;
  }
}

/** Jeton CSRF posé par le serveur à la connexion ; il change à chaque nouvelle session, donc on le relit toujours. */
export const csrfToken = () =>
  document.cookie.split("; ").find((part) => part.startsWith("mnemia_csrf="))?.slice("mnemia_csrf=".length);

let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: (() => void) | null) => { onUnauthorized = fn; };
/** Pour les appels faits sans `api()` (fetch direct d'un PDF) : même redirection vers la connexion sur 401. */
export const signalerSessionExpiree = () => { onUnauthorized?.(); };

const ERREUR_SERVEUR = "Une erreur est survenue. Réessayez dans un instant.";
const CODES: Record<number, string> = {
  400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict", 422: "validation_error", 423: "account_locked",
};

/**
 * Le backend renvoie `detail` sous trois formes : un texte, un objet { code?, message },
 * ou la liste des champs refusés par FastAPI (422). On les ramène toutes à ApiDetail.
 */
function readDetail(status: number, detail: unknown): ApiDetail {
  const code = CODES[status] ?? "server_error";
  if (typeof detail === "string") {
    // Textes par défaut de FastAPI : la route n'existe pas.
    if (detail === "Not Found" || detail === "Method Not Allowed") return { code: "http_error", message: ERREUR_SERVEUR };
    return { code, message: detail };
  }
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    let message = "Certains champs sont invalides.";
    for (const { loc, msg } of detail as { loc?: unknown[]; msg?: string }[]) {
      // Seuls les messages écrits par le backend sont en français ; ils sont préfixés par « Value error ».
      const text = msg?.startsWith("Value error, ") ? msg.slice("Value error, ".length) : null;
      const field = loc?.[1];
      if (typeof field === "string") fields[field] = text ?? "Valeur invalide.";
      else if (text) message = text;
    }
    return { code, message, ...(Object.keys(fields).length ? { fields } : {}) };
  }
  if (detail && typeof detail === "object" && "message" in detail) return { code, ...(detail as { message: string }) };
  return { code: "server_error", message: ERREUR_SERVEUR };
}

/** Renomme les champs en erreur du backend vers ceux du formulaire (ex. : `authors` → `auteurs`). */
export function renameFields(err: unknown, names: Record<string, string>): unknown {
  if (!(err instanceof ApiError) || !err.detail.fields) return err;
  const fields = Object.fromEntries(Object.entries(err.detail.fields).map(([k, v]) => [names[k] ?? k, v]));
  return new ApiError(err.status, { ...err.detail, fields });
}

/** Vrai si la route n'existe pas sur le serveur (à ne pas confondre avec une fiche introuvable). */
export const isMissingRoute = (err: unknown) =>
  err instanceof ApiError && (err.status === 405 || (err.status === 404 && ["http_error", "server_error"].includes(err.code)));

/** Appel à l'API. La session est portée par le cookie HttpOnly du serveur : aucun jeton n'est lu ni stocké ici. */
export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const h = new Headers(headers);
  if (json !== undefined) h.set("Content-Type", "application/json");
  const csrf = csrfToken();
  if ((rest.method ?? "GET") !== "GET" && csrf && !h.has("X-CSRF-Token")) h.set("X-CSRF-Token", csrf);

  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      credentials: "same-origin", cache: "no-store", ...rest, headers: h, body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  } catch (err) {
    if (rest.signal?.aborted) throw err; // requête annulée par l'appelant (navigation, nouvelle frappe) : pas une panne réseau
    throw new ApiError(0, { code: "network", message: "Connexion perdue. Vérifiez votre connexion internet puis réessayez." });
  }
  if (res.status === 204) return undefined as T;
  let body: unknown = null;
  try { body = await res.json(); } catch { /* corps vide ou non JSON */ }
  if (!res.ok) {
    if (res.status === 401 && path !== "/v1/auth/login") onUnauthorized?.();
    throw new ApiError(res.status, readDetail(res.status, (body as { detail?: unknown } | null)?.detail));
  }
  return body as T;
}
