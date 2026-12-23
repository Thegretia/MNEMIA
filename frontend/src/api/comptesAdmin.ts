import { api } from "./client";
import { v1 } from "./v1";

/**
 * Service de l'interface « Comptes et rôles » (administrateur).
 * Routes : GET /api/v1/admin/users (liste filtrable) et POST /api/v1/admin/users/{id}/{validate|reject|deactivate|
 * reactivate|unlock}, POST /admin/users/staff (compte du personnel), POST et DELETE /admin/users/{id}/roles.
 */

export type Role = "Étudiant" | "Enseignant" | "Personnel" | "Administrateur";
export type Status = "Actif" | "En attente" | "Désactivé";
export type Account = { id: string; name: string; email: string; role: Role; status: Status; date: string; codes: string[] };
export type NouveauPersonnel = { full_name: string; email: string; password: string; grade: string; role: "Personnel" | "Administrateur" };
export type ListeComptes = { items: Account[]; total: number };
export type FiltresComptes = { q: string; role: string; status: string };

/** Nombre de comptes demandés au serveur (maximum accepté : 100). */
export const PAR_PAGE = 100;

type Utilisateur = {
  id: string;
  full_name: string;
  email: string;
  account_status: string;
  roles: string[];
  created_at: string | null;
};

const CODES_ROLE: Record<string, string> = { Étudiant: "student", Enseignant: "teacher", Personnel: "admin_staff", Administrateur: "administrator" };
const CODES_STATUT: Record<string, string> = { Actif: "active", "En attente": "pending", Désactivé: "disabled" };

// Un compte peut cumuler plusieurs rôles : l'écran affiche le plus élevé.
const ORDRE: [string, Role][] = [
  ["super_admin", "Administrateur"],
  ["administrator", "Administrateur"],
  ["admin_staff", "Personnel"],
  ["teacher", "Enseignant"],
  ["student", "Étudiant"],
];
const roleAffiche = (codes: string[]): Role => ORDRE.find(([code]) => codes.includes(code))?.[1] ?? "Étudiant";

const statutAffiche = (s: string): Status => (s === "active" ? "Actif" : s === "pending" ? "En attente" : "Désactivé");

const dateAffichee = (iso: string | null) => {
  const d = iso ? new Date(iso) : null;
  return d && !Number.isNaN(d.getTime()) ? d.toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" }) : "—";
};

export type ActionCompte = "validate" | "reject" | "deactivate" | "reactivate" | "unlock";

export const comptesApi = {
  creerPersonnel: ({ role, grade, ...reste }: NouveauPersonnel) =>
    v1<unknown>("/admin/users/staff", "POST", { ...reste, grade: grade || null, roles: [CODES_ROLE[role]] }),

  /** Remplace le rôle affiché : attribue le nouveau, puis retire les autres (le serveur garde au moins un rôle). */
  changerRole: async (compte: Account, role: Role) => {
    const code = CODES_ROLE[role];
    const id = encodeURIComponent(compte.id);
    if (!compte.codes.includes(code)) await v1<unknown>(`/admin/users/${id}/roles`, "POST", { role_code: code });
    for (const ancien of compte.codes.filter((c) => c !== code)) {
      await v1<unknown>(`/admin/users/${id}/roles/${encodeURIComponent(ancien)}`, "DELETE");
    }
  },

  agir: (id: string, action: ActionCompte) => v1<unknown>(`/admin/users/${encodeURIComponent(id)}/${action}`, "POST"),

  lister: async ({ q, role, status }: FiltresComptes): Promise<ListeComptes> => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (role && CODES_ROLE[role]) params.set("role", CODES_ROLE[role]);
    if (status && CODES_STATUT[status]) params.set("status", CODES_STATUT[status]);
    params.set("page_size", String(PAR_PAGE));
    const res = await api<{ items?: Utilisateur[]; total?: number }>(`/v1/admin/users?${params}`);
    const items = (res?.items ?? []).map((u) => ({
      id: u.id,
      name: u.full_name,
      email: u.email,
      role: roleAffiche(u.roles ?? []),
      status: statutAffiche(u.account_status),
      date: dateAffichee(u.created_at),
      codes: u.roles ?? [],
    }));
    return { items, total: res?.total ?? items.length };
  },
};
