import { api } from "./client";

/**
 * Service de l'interface « Statistiques ».
 * Route : GET /api/v1/stats/overview (personnel administratif et administrateur).
 * Le serveur renvoie les décomptes ; ils sont regroupés ici sous les noms utilisés par l'écran.
 */

type CountByKey = { key: string; count: number };
type Overview = {
  memories: {
    total: number;
    by_publication_status: CountByKey[];
    by_year: { year: number | null; total: number; published: number }[];
  };
  accounts: { total: number; by_status: CountByKey[] };
};

export type Statistiques = {
  total: number;
  publies: number;
  aVerifier: number;
  depublies: number;
  archives: number;
  comptes: number;
  comptesActifs: number;
  comptesEnAttente: number;
  /** Du plus ancien au plus récent ; les fiches sans année en dernier. */
  parAnnee: { annee: string; total: number }[];
};

const compte = (liste: CountByKey[] | undefined, cle: string) => liste?.find((x) => x.key === cle)?.count ?? 0;

export const statsApi = {
  apercu: async (): Promise<Statistiques> => {
    const o = await api<Overview>("/v1/stats/overview");
    const statuts = o.memories.by_publication_status;
    const annees = [...o.memories.by_year].sort((a, b) => (a.year ?? Infinity) - (b.year ?? Infinity));
    return {
      total: o.memories.total,
      publies: compte(statuts, "published"),
      aVerifier: compte(statuts, "needs_review"),
      depublies: compte(statuts, "unpublished"),
      archives: compte(statuts, "archived"),
      comptes: o.accounts.total,
      comptesActifs: compte(o.accounts.by_status, "active"),
      comptesEnAttente: compte(o.accounts.by_status, "pending"),
      parAnnee: annees.map((x) => ({ annee: x.year === null ? "Année non renseignée" : String(x.year), total: x.total })),
    };
  },
};
