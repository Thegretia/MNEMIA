import { api, ApiError } from "./client";

/**
 * Service de l'interface « Catalogue ».
 * Routes : GET /api/v1/memoires (recherche, les droits sont appliqués par le serveur) et GET /api/v1/references.
 * Un étudiant ou un enseignant ne reçoit que les mémoires publiés et consultables.
 */

export type Notice = {
  id: string;
  theme: string;
  auteurs: string[];
  encadrants: string[];
  annee: number | null;
  filiere: string;
  resume: string;
  /** Le serveur ne fournit pas de mots-clés par mémoire. */
  motsCles: string[];
};

export type FiliereRef = { code: string; libelle: string };
export type ReferencesCatalogue = { filieres: FiliereRef[]; annees: number[] };
export type ResultatCatalogue = { items: Notice[]; total: number };
export type Criteres = { q: string; annee: string; filiere: string };

/** Nombre de notices demandées au serveur (maximum accepté : 100). */
export const PAR_PAGE = 100;

type Item = {
  id: string;
  theme: string | null;
  resume: string | null;
  annee: number | null;
  filiere: { code: string; libelle?: string; affichage?: string } | null;
  auteurs: string[];
  encadrants: string[];
};

const versNotice = (m: Item): Notice => ({
  id: m.id,
  theme: m.theme ?? "Thème à renseigner",
  auteurs: m.auteurs ?? [],
  encadrants: m.encadrants ?? [],
  annee: m.annee,
  filiere: m.filiere ? (m.filiere.affichage ?? m.filiere.libelle ?? m.filiere.code) : "Filière non renseignée",
  resume: m.resume ?? "",
  motsCles: [],
});

export const catalogueApi = {
  rechercher: async ({ q, annee, filiere }: Criteres, signal?: AbortSignal): Promise<ResultatCatalogue> => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (annee) params.set("annee", annee);
    if (filiere) params.set("filiere", filiere);
    params.set("page_size", String(PAR_PAGE));
    const res = await api<{ items?: Item[]; total?: number }>(`/v1/memoires?${params}`, { signal });
    const items = (res?.items ?? []).map(versNotice);
    return { items, total: res?.total ?? items.length };
  },

  references: async (): Promise<ReferencesCatalogue> => {
    const res = await api<{ filieres?: { code: string; libelle?: string; affichage?: string }[]; annees?: number[] }>("/v1/references");
    return {
      filieres: (res?.filieres ?? []).map((f) => ({ code: f.code, libelle: f.affichage ?? f.libelle ?? f.code })),
      annees: res?.annees ?? [],
    };
  },
};

/** Message à afficher quand le catalogue ne répond pas. */
export const messageCatalogue = (err: unknown) =>
  err instanceof ApiError ? err.message : "Le catalogue n'a pas pu être chargé. Réessayez dans un instant.";
