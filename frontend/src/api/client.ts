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

/** Local interface-review mode. It is intentionally available only in Vite development. */
export const demoMode = import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE === "true";

const demoUsers = [
  { id: 1, full_name: "Amina Admin", email: "admin@mnemia.local", profile: "etudiant" as const, identifier: "ADM-001", roles: ["admin" as const], status: "actif" },
  { id: 2, full_name: "Moussa Personnel", email: "personnel@mnemia.local", profile: "etudiant" as const, identifier: "PER-002", roles: ["personnel" as const], status: "actif" },
  { id: 3, full_name: "Fatou Enseignante", email: "enseignant@mnemia.local", profile: "enseignant" as const, identifier: "ENS-003", roles: ["enseignant" as const], status: "actif" },
  { id: 4, full_name: "Koffi Étudiant", email: "etudiant@mnemia.local", profile: "etudiant" as const, identifier: "ETU-004", roles: ["etudiant" as const], status: "actif" },
];

const demoMemoires = [
  { id: 201, theme: "Classification automatique des pages de garde par réseaux convolutifs légers", auteurs: ["Ngo Bassa Line"], encadrants: ["Pr. Mbarga Étienne"], annee: 2026, filiere: { code: "SDIA", libelle: "Sciences des données et IA", affichage: "SDIA" }, status: "a_verifier", acces: "normal", embargo_until: null, doublon_probable: false, created_at: "2026-11-18T10:00:00Z" },
  { id: 202, theme: "Recherche sémantique dans un corpus de mémoires universitaires", auteurs: ["Mabou Nadège", "Tchoumi Armand"], encadrants: ["Dr. Ekambi Paul"], annee: 2025, filiere: { code: "SDIA", libelle: "Sciences des données et IA", affichage: "SDIA" }, status: "publie", acces: "normal", embargo_until: null, doublon_probable: false, created_at: "2026-10-02T09:30:00Z" },
  { id: 203, theme: "Prévision de la consommation électrique par réseaux récurrents", auteurs: ["Mouafo Kevin"], encadrants: ["Pr. Mbarga Étienne", "Dr. Ekambi Paul"], annee: 2024, filiere: { code: "GE", libelle: "Génie électrique", affichage: "Génie électrique" }, status: "publie", acces: "embargo", embargo_until: "2027-01-01", doublon_probable: false, created_at: "2026-08-14T14:15:00Z" },
  { id: 204, theme: "Détection des défauts routiers à partir d’images mobiles", auteurs: ["Fotsing Mireille"], encadrants: ["Dr. Ngassa Hélène"], annee: 2025, filiere: { code: "GL", libelle: "Génie logiciel", affichage: "Génie logiciel" }, status: "depublie", acces: "normal", embargo_until: null, doublon_probable: true, created_at: "2026-07-09T08:45:00Z" },
];
let demoBackups = [
  { id: "demo-backup-02", created_at: "2026-12-18T10:30:00Z", status: "terminee", includes: { database: true, files: true }, size_bytes: 183500000, files_count: 42, integrity_ok: true, created_by: "Amina Admin", error: null },
  { id: "demo-backup-01", created_at: "2026-12-11T16:10:00Z", status: "terminee", includes: { database: true, files: true }, size_bytes: 176200000, files_count: 39, integrity_ok: true, created_by: "Amina Admin", error: null },
];
const demoLot = {
  id: 31, created_at: "2026-12-19T09:20:00Z", total: 3, finished: true,
  counts: { recu: 0, en_attente: 0, en_cours: 0, termine: 2, non_reconnu: 1, echoue: 0 },
  rejected: [],
  files: [
    { id: 3101, filename: "memoire_classification_cnn.pdf", size_bytes: 2840000, status: "termine", progress: 100, message: "Fiche extraite, en attente de vérification.", memoire_id: 201 },
    { id: 3102, filename: "recherche_semantique.pdf", size_bytes: 1960000, status: "termine", progress: 100, message: "Fiche extraite, en attente de vérification.", memoire_id: 202 },
    { id: 3103, filename: "page_garde_scan.pdf", size_bytes: 640000, status: "non_reconnu", progress: 100, message: "Page de garde non reconnue. Une saisie manuelle est nécessaire.", memoire_id: null },
  ],
};

async function demoApi<T>(path: string, init: RequestInit & { json?: unknown }): Promise<T> {
  const json = init.json as Record<string, unknown> | undefined;
  const [pathname, query = ""] = path.split("?");
  const email = String(json?.email ?? "").toLowerCase();
  const token = new Headers(init.headers).get("Authorization")?.replace(/^Bearer\s+/i, "") ?? tokenStore.get() ?? "";
  const current = demoUsers.find((u) => token === `demo:${u.email}`) ?? demoUsers[0];
  const result = (() => {
    if (path === "/auth/login" && init.method === "POST") {
      const user = demoUsers.find((u) => u.email === email);
      if (!user || json?.password !== "mnemia-demo") throw new ApiError(401, { code: "invalid_credentials", message: "Identifiants de démonstration invalides." });
      return { access_token: `demo:${user.email}`, user };
    }
    if (path === "/auth/me") return current;
    if (path === "/auth/register") return { email };
    if (path === "/auth/confirm-email") return { email: String(json?.email ?? ""), profile: "etudiant", status: "actif" };
    if (path === "/auth/resend-confirmation") return { message: "Email de démonstration envoyé." };
    if (path.startsWith("/v1/")) {
      if (path === "/v1/auth/login" || path === "/v1/auth/me") return { id: String(current.id), full_name: current.full_name, email: current.email, roles: current.roles.map((r) => ({ admin: "administrator", personnel: "admin_staff", etudiant: "student", enseignant: "teacher" }[r])), account_status: "active" };
      if (path.endsWith("/admin/audit-logs/actions")) return ["reference.program_created", "reference.program_updated", "role.granted", "account.validated", "memory.access_update"];
      if (path.includes("/admin/audit-logs")) return { items: [
        { id: "demo-log-1", created_at: "2026-12-19T09:21:00Z", actor_name: "Moussa Personnel", actor_id: "2", action: "reference.program_updated", target_type: "program", target_id: "SDIA", outcome: "success" },
        { id: "demo-log-2", created_at: "2026-12-18T10:32:00Z", actor_name: "Amina Admin", actor_id: "1", action: "account.validated", target_type: "user", target_id: "4", outcome: "success" },
        { id: "demo-log-3", created_at: "2026-12-17T15:07:00Z", actor_name: "Système", actor_id: null, action: "memory.access_update", target_type: "memory", target_id: "202", outcome: "denied" },
      ], page: 1, page_size: 10, total: 3 };
      if (path.includes("/admin/users")) return { items: demoUsers.filter((u) => !query || u.full_name.toLowerCase().includes(new URLSearchParams(query).get("q")?.toLowerCase() ?? "")).map((u) => ({ id: String(u.id), full_name: u.full_name, email: u.email, roles: u.roles })), page: 1, page_size: 10, total: demoUsers.length };
      if (path.includes("/references/programs")) return [{ id: "1", code: "SDIA", name: "Sciences des données et intelligence artificielle", is_active: true }, { id: "2", code: "GE", name: "Génie électrique", is_active: true }, { id: "3", code: "GL", name: "Génie logiciel", is_active: true }];
      if (path.includes("/references/years")) return [{ id: "1", year: 2026, is_active: true }, { id: "2", year: 2025, is_active: true }, { id: "3", year: 2024, is_active: true }];
      if (path.includes("/references/teachers")) return [{ id: "1", full_name: "Fatou Enseignante", email: "enseignant@mnemia.local", grade: "Maître de conférences", is_active: true }, { id: "2", full_name: "Ekambi Paul", email: "paul.ekambi@mnemia.local", grade: "Chargé de cours", is_active: true }];
      return {};
    }
    if (path === "/references") return { filieres: [{ code: "INFO", libelle: "Informatique", affichage: "Informatique" }, { code: "GE", libelle: "Génie électrique", affichage: "Génie électrique" }], annees: [2025, 2024, 2023] };
    if (pathname === "/memoires" && query) {
      const params = new URLSearchParams(query);
      const q = (params.get("q") ?? "").toLowerCase();
      const status = params.get("statut");
      const filtered = demoMemoires.filter((m) => (!status || m.status === status) && (!q || `${m.theme} ${m.auteurs.join(" ")} ${m.encadrants.join(" ")}`.toLowerCase().includes(q)));
      return { items: filtered, total: filtered.length, page: Number(params.get("page") ?? 1), page_size: Number(params.get("page_size") ?? 20), counts: { a_verifier: 1, publie: 2, depublie: 1, archive: 0, total: 4 } };
    }
    if (pathname.startsWith("/memoires/")) {
      const memory = demoMemoires.find((m) => String(m.id) === pathname.split("/")[2]) ?? demoMemoires[0];
      return { ...memory, pdf: { nom: `memoire-${memory.id}.pdf`, pages: 58, taille_octets: 2840000 } };
    }
    if (pathname.startsWith("/memoires")) return { items: demoMemoires, total: demoMemoires.length, page: 1, page_size: 20, counts: { a_verifier: 1, publie: 2, depublie: 1, archive: 0, total: 4 } };
    if (pathname === "/admin/backups" && init.method === "POST") {
      const backup = { id: `demo-backup-${Date.now()}`, created_at: new Date().toISOString(), status: "terminee", includes: { database: true, files: true }, size_bytes: 184000000, files_count: 43, integrity_ok: true, created_by: current.full_name, error: null };
      demoBackups = [backup, ...demoBackups];
      return backup;
    }
    if (pathname.startsWith("/admin/backups")) return { items: demoBackups };
    if (pathname === "/admin/restore") return { status: "terminee", message: "Restauration simulée en mode démonstration." };
    if (pathname === "/imports/latest") return demoLot;
    if (pathname === "/imports" && init.method === "POST") return { ...demoLot, id: demoLot.id + 1, created_at: new Date().toISOString(), total: 1, counts: { ...demoLot.counts, termine: 1, non_reconnu: 0 }, files: [{ id: Date.now(), filename: "nouveau-memoire.pdf", size_bytes: 2400000, status: "termine", progress: 100, message: "Fiche extraite, en attente de vérification.", memoire_id: 201 }] };
    if (pathname.startsWith("/imports/files/")) return { ...demoLot.files[0], status: "termine", progress: 100 };
    if (path.startsWith("/enseignants/me/encadrements")) return { items: [] };
    if (path.startsWith("/users/me")) return current;
    return {};
  })();
  return result as T;
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}): Promise<T> {
  if (demoMode) return demoApi<T>(path, init);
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
