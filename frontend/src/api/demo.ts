/**
 * Mode démonstration : parcourir toutes les interfaces sans backend (`npm run dev:demo`).
 *
 * Il remplace `fetch` pour les seules adresses `/api/...` et répond comme le backend (/api/v1, cookie de session),
 * avec des données fictives gardées en mémoire. Rien n'est enregistré : un rechargement de la page remet tout à zéro.
 * Réservé au serveur de développement : dans la version finale, `demoMode` vaut `false` et ce code n'est pas inclus.
 *
 * Comptes : admin@mnemia.local, personnel@mnemia.local, enseignant@mnemia.local, etudiant@mnemia.local
 * (mot de passe commun : mnemia-demo).
 */
export const demoMode = import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE === "true";

export const DEMO_PASSWORD = "mnemia-demo";

type Json = Record<string, unknown>;
type Access = "normal" | "confidentiel" | "embargo";
type Status = "a_verifier" | "publie" | "depublie" | "archive";

type DemoUser = { id: string; full_name: string; email: string; roles: string[]; matricule: string | null; grade: string | null };
type DemoMemoire = {
  id: string; theme: string; abstract: string; year: number; program: string; authors: string[]; supervisors: string[];
  status: Status; access: Access; embargo_until: string | null; created_at: string;
};

const SESSION_KEY = "mnemia.demo.session";

const PROGRAMS: Record<string, string> = {
  SDIA: "Sciences des données et intelligence artificielle",
  GE: "Génie électrique",
  GL: "Génie logiciel",
};

const users: DemoUser[] = [
  { id: "u-1", full_name: "Amina Admin", email: "admin@mnemia.local", roles: ["administrator"], matricule: null, grade: "Administratrice" },
  { id: "u-2", full_name: "Moussa Personnel", email: "personnel@mnemia.local", roles: ["admin_staff"], matricule: null, grade: "Personnel administratif" },
  { id: "u-3", full_name: "Fatou Enseignante", email: "enseignant@mnemia.local", roles: ["teacher"], matricule: null, grade: "Maître de conférences" },
  { id: "u-4", full_name: "Koffi Étudiant", email: "etudiant@mnemia.local", roles: ["student"], matricule: "ETU-004", grade: null },
];

let memoires: DemoMemoire[] = [
  { id: "201", theme: "Classification automatique des pages de garde par réseaux convolutifs légers", abstract: "Étude de modèles convolutifs légers pour reconnaître la page de garde d'un mémoire et en extraire les champs.", year: 2026, program: "SDIA", authors: ["Ngo Bassa Line"], supervisors: ["Fatou Enseignante"], status: "a_verifier", access: "normal", embargo_until: null, created_at: "2026-11-18T10:00:00Z" },
  { id: "202", theme: "Recherche sémantique dans un corpus de mémoires universitaires", abstract: "Indexation vectorielle d'un corpus de mémoires et évaluation de la recherche par le sens.", year: 2025, program: "SDIA", authors: ["Mabou Nadège", "Tchoumi Armand"], supervisors: ["Ekambi Paul"], status: "publie", access: "normal", embargo_until: null, created_at: "2026-10-02T09:30:00Z" },
  { id: "203", theme: "Prévision de la consommation électrique par réseaux récurrents", abstract: "Comparaison de modèles GRU et LSTM pour prévoir la consommation d'un campus.", year: 2024, program: "GE", authors: ["Mouafo Kevin"], supervisors: ["Fatou Enseignante", "Ekambi Paul"], status: "publie", access: "embargo", embargo_until: "2027-01-01", created_at: "2026-08-14T14:15:00Z" },
  { id: "204", theme: "Détection des défauts routiers à partir d'images mobiles", abstract: "Détection d'objets sur des images prises au téléphone pour cartographier les nids-de-poule.", year: 2025, program: "GL", authors: ["Fotsing Mireille"], supervisors: ["Ngassa Hélène"], status: "depublie", access: "normal", embargo_until: null, created_at: "2026-07-09T08:45:00Z" },
];

let backups = [
  { id: "demo-backup-02", created_at: "2026-12-18T10:30:00Z", status: "terminee", includes: { database: true, files: true }, size_bytes: 183500000, files_count: 42, integrity_ok: true, created_by: "Amina Admin", error: null },
  { id: "demo-backup-01", created_at: "2026-12-11T16:10:00Z", status: "terminee", includes: { database: true, files: true }, size_bytes: 176200000, files_count: 39, integrity_ok: true, created_by: "Amina Admin", error: null },
];

const lots = new Map<string, Json>();

const references = {
  programs: Object.entries(PROGRAMS).map(([code, name], i) => ({ id: String(i + 1), code, name, is_active: true })),
  years: [2026, 2025, 2024].map((year, i) => ({ id: String(i + 1), year, is_active: true })),
  teachers: [
    { id: "1", full_name: "Fatou Enseignante", email: "enseignant@mnemia.local", grade: "Maître de conférences", is_active: true },
    { id: "2", full_name: "Ekambi Paul", email: "paul.ekambi@mnemia.local", grade: "Chargé de cours", is_active: true },
  ],
};

const auditLogs = [
  { id: "demo-log-1", created_at: "2026-12-19T09:21:00Z", actor_name: "Moussa Personnel", actor_id: "u-2", action: "reference.program_updated", target_type: "program", target_id: "SDIA", outcome: "success" },
  { id: "demo-log-2", created_at: "2026-12-18T10:32:00Z", actor_name: "Amina Admin", actor_id: "u-1", action: "account.validated", target_type: "user", target_id: "u-4", outcome: "success" },
  { id: "demo-log-3", created_at: "2026-12-17T15:07:00Z", actor_name: "Système", actor_id: null, action: "memory.access_update", target_type: "memory", target_id: "202", outcome: "denied" },
];

/* ---------- Réponses ---------- */

const json = (body: unknown, status = 200, headers: Record<string, string> = {}) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

const error = (status: number, message: string, code?: string) => json({ detail: code ? { code, message } : message }, status);

/** Petit PDF d'une page, pour le lecteur. */
const PDF = "%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n4 0 obj<</Length 66>>stream\nBT /F1 18 Tf 72 720 Td (MNEMIA - Document de demonstration) Tj ET\nendstream endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF";

const pdf = (id: string) =>
  new Response(new Blob([PDF], { type: "application/pdf" }), {
    status: 200,
    headers: { "Content-Type": "application/pdf", "Content-Length": String(PDF.length), "Content-Disposition": `inline; filename="memoire-${id}.pdf"` },
  });

/* ---------- Session ---------- */

const currentUser = () => {
  const email = sessionStorage.getItem(SESSION_KEY);
  return users.find((u) => u.email === email) ?? null;
};

const session = (u: DemoUser) => ({ id: u.id, full_name: u.full_name, email: u.email, roles: u.roles, account_status: "active" });
const profile = (u: DemoUser) => ({ ...session(u), matricule: u.matricule, grade: u.grade });

/* ---------- Conversions vers les formes du backend ---------- */

const STATUS_SERVER = { a_verifier: "needs_review", publie: "published", depublie: "unpublished", archive: "archived" } as const;
const ACCESS_SERVER = { normal: "normal", confidentiel: "confidential", embargo: "embargoed" } as const;
const ACCESS_SCREEN = { normal: "normal", confidential: "confidentiel", embargoed: "embargo" } as const;

const filiere = (code: string) => ({ code, libelle: PROGRAMS[code] ?? code, affichage: PROGRAMS[code] ?? code });

/** GET /v1/memoires et /v1/memoires/{id} (catalogue). */
const catalogue = (m: DemoMemoire) => ({
  id: m.id, theme: m.theme, resume: m.abstract, annee: m.year, filiere: filiere(m.program), auteurs: m.authors, encadrants: m.supervisors,
  status: m.status, acces: m.access, embargo_until: m.embargo_until, created_at: m.created_at, pdf_url: `/api/v1/memoires/${m.id}/pdf`,
});

/** /v1/staff/memories/{id} (personnel). */
const staff = (m: DemoMemoire) => ({
  id: m.id, theme: m.theme, abstract: m.abstract, year: m.year, program_code: m.program, authors: m.authors, supervisors: m.supervisors,
  publication_status: STATUS_SERVER[m.status], review_status: m.status === "a_verifier" ? "not_reviewed" : "approved",
  access_level: ACCESS_SERVER[m.access], embargo_until: m.embargo_until,
  missing_fields: m.abstract ? [] : ["abstract"],
});

const counts = () => {
  const c = { a_verifier: 0, publie: 0, depublie: 0, archive: 0, total: memoires.length };
  memoires.forEach((m) => (c[m.status] += 1));
  return c;
};

function listMemoires(params: URLSearchParams) {
  const q = (params.get("q") ?? "").toLowerCase();
  const items = memoires.filter((m) =>
    (!params.get("statut") || m.status === params.get("statut")) &&
    (!params.get("annee") || String(m.year) === params.get("annee")) &&
    (!params.get("filiere") || m.program === params.get("filiere")) &&
    (!params.get("acces") || m.access === params.get("acces")) &&
    (!q || `${m.theme} ${m.authors.join(" ")} ${m.supervisors.join(" ")}`.toLowerCase().includes(q)));
  return { items: items.map(catalogue), total: items.length, page: Number(params.get("page") ?? 1), page_size: Number(params.get("page_size") ?? 20), counts: counts() };
}

function updateMemoire(id: string, body: Json) {
  memoires = memoires.map((m) => m.id !== id ? m : {
    ...m,
    theme: typeof body.theme === "string" ? body.theme : m.theme,
    abstract: body.abstract === undefined ? m.abstract : String(body.abstract ?? ""),
    year: typeof body.year === "number" ? body.year : m.year,
    program: typeof body.program_code === "string" ? body.program_code : m.program,
    authors: Array.isArray(body.authors) ? body.authors.map(String) : m.authors,
    supervisors: Array.isArray(body.supervisors) ? body.supervisors.map(String) : m.supervisors,
  });
}

const setStatus = (id: string, status: Status) => { memoires = memoires.map((m) => (m.id === id ? { ...m, status } : m)); };

/* ---------- Routes ---------- */

async function readBody(init?: RequestInit): Promise<Json> {
  if (typeof init?.body !== "string") return {};
  try { return JSON.parse(init.body) as Json; } catch { return {}; }
}

async function route(method: string, path: string, params: URLSearchParams, init?: RequestInit): Promise<Response> {
  const body = await readBody(init);

  // Compte et session
  if (path === "/v1/auth/login" && method === "POST") {
    const user = users.find((u) => u.email === String(body.email ?? "").toLowerCase());
    if (!user || body.password !== DEMO_PASSWORD) return error(401, "Identifiants de démonstration invalides.", "invalid_credentials");
    sessionStorage.setItem(SESSION_KEY, user.email);
    document.cookie = "mnemia_csrf=demo; path=/";
    return json(session(user));
  }
  if (path === "/v1/auth/register") return json({ email: body.email }, 201);
  if (path === "/v1/auth/email/confirm") return json({ email: "etudiant@mnemia.local", account_status: "pending_validation" });
  if (path === "/v1/auth/email/resend-confirmation") return json({ message: "Lien de démonstration envoyé." });

  const user = currentUser();
  if (!user) return error(401, "Not authenticated");

  if (path === "/v1/auth/me") return json(session(user));
  if (path === "/v1/auth/logout") {
    sessionStorage.removeItem(SESSION_KEY);
    document.cookie = "mnemia_csrf=; path=/; max-age=0";
    return json(null, 204);
  }
  if (path === "/v1/profile" && method === "GET") return json(profile(user));
  if (path === "/v1/profile" && method === "PATCH") {
    if (typeof body.full_name === "string") user.full_name = body.full_name;
    if (typeof body.matricule === "string") user.matricule = body.matricule;
    if (typeof body.grade === "string") user.grade = body.grade;
    return json(profile(user));
  }
  if (path === "/v1/profile/password") return json(null, 204);

  // Catalogue, fiche et lecteur
  if (path === "/v1/references") return json({ filieres: Object.keys(PROGRAMS).map(filiere), annees: [2026, 2025, 2024] });
  if (path === "/v1/memoires") return json(listMemoires(params));
  let m = /^\/v1\/memoires\/([^/]+)(\/pdf)?$/.exec(path);
  if (m) {
    const found = memoires.find((x) => x.id === m![1]);
    if (!found) return error(404, "Mémoire introuvable.", "not_found");
    return m[2] ? pdf(found.id) : json(catalogue(found));
  }
  if (path === "/v1/recherche/page") return json({ resultats: memoires.filter((x) => x.status === "publie").map((x) => ({ id: x.id, theme: x.theme, annee: x.year })) });
  if (path === "/v1/enseignants/me/memoires-encadres") {
    const items = Number(params.get("offset") ?? 0) > 0 ? [] : memoires.filter((x) => x.supervisors.includes(user.full_name));
    return json(items.map((x) => ({ id: x.id, theme: x.theme, annee: x.year, filiere: filiere(x.program), auteurs: x.authors, status: STATUS_SERVER[x.status] })));
  }

  // Gestion des mémoires (personnel)
  if (path === "/v1/staff/memories" && method === "POST") {
    const created: DemoMemoire = { id: String(Date.now()), theme: String(body.theme ?? "Sans titre"), abstract: String(body.abstract ?? ""), year: Number(body.year ?? 2026), program: String(body.program_code ?? "SDIA"), authors: (body.authors as string[]) ?? [], supervisors: (body.supervisors as string[]) ?? [], status: "a_verifier", access: "normal", embargo_until: null, created_at: new Date().toISOString() };
    memoires = [created, ...memoires];
    return json(staff(created), 201);
  }
  m = /^\/v1\/staff\/memories\/([^/]+)(?:\/([a-z]+))?$/.exec(path);
  if (m) {
    const [, id, action] = m;
    const found = memoires.find((x) => x.id === id);
    if (!found) return error(404, "Mémoire introuvable.", "not_found");
    if (!action && method === "PATCH") updateMemoire(id, body);
    if (action === "duplicates") return json([]);
    if (action === "pdf") return json({ id });
    if (action === "access") {
      const access = ACCESS_SCREEN[String(body.access_level) as keyof typeof ACCESS_SCREEN] ?? "normal";
      memoires = memoires.map((x) => (x.id === id ? { ...x, access, embargo_until: (body.embargo_until as string | null) ?? null } : x));
    }
    if (action === "review" && body.status === "rejected") memoires = memoires.filter((x) => x.id !== id);
    if (action === "publish") setStatus(id, "publie");
    if (action === "unpublish") setStatus(id, "depublie");
    if (action === "archive") setStatus(id, "archive");
    if (action === "restore") setStatus(id, "publie");
    const updated = memoires.find((x) => x.id === id);
    return json(updated ? staff(updated) : {});
  }

  // Import
  if (path === "/v1/staff/imports/batch" && method === "POST") {
    const files = init?.body instanceof FormData ? init.body.getAll("files").filter((f): f is File => f instanceof File) : [];
    const id = `lot-${Date.now()}`;
    const lot = {
      id, status: "completed", total_files: files.length, created_at: new Date().toISOString(),
      files: files.map((f, i) => ({
        job_id: `${id}-${i}`, document_id: `${id}-doc-${i}`, memory_id: i === 0 ? "201" : null, filename: f.name, document_status: "ready",
        status: i === files.length - 1 && files.length > 1 ? "not_recognized" : "succeeded", progress: 100, pdf_pages: 58, error_code: null,
        error_message: i === files.length - 1 && files.length > 1 ? "Page de garde non reconnue. Une saisie manuelle est nécessaire." : null,
      })),
    };
    lots.set(id, lot);
    return json(lot, 201);
  }
  m = /^\/v1\/staff\/imports\/([^/]+)$/.exec(path);
  if (m) return lots.has(m[1]) ? json(lots.get(m[1])) : error(404, "Lot introuvable.", "not_found");

  // Administration
  if (path === "/v1/admin/backups" && method === "POST") {
    const backup = { id: `demo-backup-${Date.now()}`, created_at: new Date().toISOString(), status: "terminee", includes: { database: true, files: true }, size_bytes: 184000000, files_count: 43, integrity_ok: true, created_by: user.full_name, error: null };
    backups = [backup, ...backups];
    return json(backup, 201);
  }
  if (path === "/v1/admin/backups") return json({ items: backups });
  if (path === "/v1/admin/restore") return json({ status: "terminee", message: "Restauration simulée en mode démonstration." });
  if (path === "/v1/admin/audit-logs/actions") return json([...new Set(auditLogs.map((l) => l.action))]);
  if (path === "/v1/admin/audit-logs") return json({ items: auditLogs, page: 1, page_size: 10, total: auditLogs.length });
  if (path === "/v1/admin/users") {
    const q = (params.get("q") ?? "").toLowerCase();
    const items = users
      .filter((u) => (!q || `${u.full_name} ${u.email}`.toLowerCase().includes(q)) && (!params.get("role") || u.roles.includes(params.get("role")!)) && (!params.get("status") || params.get("status") === "active"))
      .map((u) => ({ id: u.id, full_name: u.full_name, email: u.email, roles: u.roles, account_status: "active", created_at: "2026-09-01T08:00:00Z" }));
    return json({ items, page: 1, page_size: 100, total: items.length });
  }
  if (path === "/v1/stats/overview") {
    const c = counts();
    const parAnnee = [...new Set(memoires.map((m) => m.year))].sort().map((year) => ({ year, total: memoires.filter((m) => m.year === year).length, published: memoires.filter((m) => m.year === year && m.status === "publie").length }));
    return json({
      memories: {
        total: c.total,
        by_publication_status: [{ key: "needs_review", count: c.a_verifier }, { key: "published", count: c.publie }, { key: "unpublished", count: c.depublie }, { key: "archived", count: c.archive }],
        by_year: parAnnee,
      },
      accounts: { total: users.length, by_status: [{ key: "active", count: users.length }] },
    });
  }
  m = /^\/v1\/references\/(programs|years|teachers)(?:\/([^/]+))?$/.exec(path);
  if (m) {
    const list = references[m[1] as keyof typeof references] as Json[];
    if (method === "GET") return json(list);
    if (method === "POST") {
      const item = { id: String(Date.now()), is_active: true, ...body };
      list.push(item);
      return json(item, 201);
    }
    const item = list.find((x) => x.id === m![2]);
    if (!item) return error(404, "Élément introuvable.", "not_found");
    Object.assign(item, body);
    return json(item);
  }

  // Route absente du backend de démonstration : même réponse qu'une route absente de FastAPI.
  return error(404, "Not Found");
}

/** Remplace `fetch` pour les adresses /api/... ; les autres requêtes (images, polices…) ne changent pas. */
export function installDemo() {
  const realFetch = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url, location.origin);
    if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) return realFetch(input, init);
    const method = (init?.method ?? (input instanceof Request ? input.method : "GET")).toUpperCase();
    await new Promise((r) => setTimeout(r, 150)); // un léger délai, pour voir les états de chargement
    return route(method, url.pathname.slice("/api".length).replace(/\/$/, ""), url.searchParams, init);
  };
}
