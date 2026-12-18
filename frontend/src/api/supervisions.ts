import { api } from "./client";
import { callServerFeature } from "./serverFeatures";

/**
 * Service de l'interface 12 « Mes encadrements ».
 * Route : GET /api/enseignants/me/encadrements (dossier de conception, À VALIDER, non implémentée).
 * Le serveur doit renvoyer uniquement les mémoires PUBLIÉS que l'enseignant connecté a encadrés
 * et auxquels il a accès (confidentialité / embargo contrôlés côté serveur).
 * Les noms de champs suivent ceux déjà utilisés dans docs/api-revue-modification.md (tâches 15-16).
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

export type SupervisionsResponse = { items: SupervisedThesis[] };

export const SUPERVISIONS_ENDPOINT = "/enseignants/me/encadrements";

export const supervisionsApi = {
  list: (): Promise<SupervisedThesis[]> =>
    callServerFeature("supervisions", async () => {
      const res = await api<SupervisionsResponse>(SUPERVISIONS_ENDPOINT);
      return Array.isArray(res?.items) ? res.items : [];
    }),
};
