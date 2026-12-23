import { api } from "./client";
import { callServerFeature } from "./serverFeatures";

/**
 * Service de l'interface 12 « Mes encadrements ».
 * Route : GET /api/v1/enseignants/me/memoires-encadres (liste de MemoryItem, 50 par page).
 * Le serveur applique les règles de visibilité du catalogue ; on ne garde que les mémoires publiés.
 */

export type Filiere = { code: string; libelle?: string };

export type SupervisedThesis = {
  id: number | string;
  theme: string;
  /** Plusieurs auteurs possibles : liste, jamais concaténée côté serveur. */
  auteurs: string[];
  /** Année de soutenance. `null` si elle n'est pas renseignée dans la fiche. */
  annee: number | null;
  filiere: Filiere | null;
};

/** Élément renvoyé par le serveur (backend/schemas/search.py, MemoryItem). */
type MemoryItem = {
  id: string;
  theme: string | null;
  annee: number | null;
  filiere: { code: string; libelle?: string } | null;
  auteurs: string[];
  status: string;
};

export const SUPERVISIONS_ENDPOINT = "/v1/enseignants/me/memoires-encadres";
const PAR_PAGE = 100;

export const supervisionsApi = {
  list: (): Promise<SupervisedThesis[]> =>
    callServerFeature("supervisions", async () => {
      const tous: MemoryItem[] = [];
      // Le serveur pagine : on lit toutes les pages (au plus 20, par sécurité).
      for (let page = 0; page < 20; page += 1) {
        const lot = await api<MemoryItem[]>(`${SUPERVISIONS_ENDPOINT}?limit=${PAR_PAGE}&offset=${page * PAR_PAGE}`);
        if (!Array.isArray(lot)) break;
        tous.push(...lot);
        if (lot.length < PAR_PAGE) break;
      }
      return tous
        .filter((m) => m.status === "publie")
        .map((m) => ({
          id: m.id,
          theme: m.theme ?? "",
          auteurs: Array.isArray(m.auteurs) ? m.auteurs : [],
          annee: m.annee ?? null,
          filiere: m.filiere ? { code: m.filiere.code, libelle: m.filiere.libelle } : null,
        }));
    }),
};
