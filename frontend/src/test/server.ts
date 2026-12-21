/**
 * Faux serveur pour les TESTS uniquement : remplace window.fetch le temps d'un test.
 * Chaque route est déclarée explicitement ; toute requête non prévue échoue en 404 générique
 * (comme FastAPI quand une route n'existe pas) et reste visible dans `calls`.
 */
import { vi } from "vitest";

export type Handler = (body: unknown) => { status: number; body?: unknown; headers?: Record<string, string> } | "network-error";
export type Call = { method: string; path: string; body: unknown; csrf: string | null };

export function fakeServer(routes: Record<string, Handler>) {
  const calls: Call[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const path = String(input);
    const method = (init.method ?? "GET").toUpperCase();
    const body = typeof init.body === "string" ? JSON.parse(init.body) : null;
    const csrf = new Headers(init.headers).get("X-CSRF-Token");
    calls.push({ method, path, body, csrf });
    const h = routes[`${method} ${path}`];
    if (!h) return new Response(JSON.stringify({ detail: "Not Found" }), { status: 404 });
    const r = h(body);
    if (r === "network-error") throw new TypeError("Failed to fetch");
    return new Response(r.body === undefined ? null : JSON.stringify(r.body), { status: r.status, headers: { "Content-Type": "application/json", ...r.headers } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls };
}

export const ok = (body?: unknown) => () => ({ status: body === undefined ? 204 : 200, body });
export const fail = (status: number, code: string, message: string, extra: Record<string, unknown> = {}) =>
  () => ({ status, body: { detail: { code, message, ...extra } } });
/** Erreur telle que le backend l'écrit le plus souvent : `detail` est un simple texte. */
export const refuse = (status: number, detail: unknown) => () => ({ status, body: { detail } });
