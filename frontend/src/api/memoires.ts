import { api, ApiError, demoMode, tokenStore, type ApiDetail } from "./client";

/**
 * Service des interfaces 15 « Revue de fiche » et 16 « Modification d'un mémoire »
 * (personnel administratif et administrateur).
 *
 * Aucune de ces routes n'existe encore côté backend : le service est DÉSACTIVÉ par défaut.
 * Il n'envoie aucune requête et renvoie l'erreur `not_implemented`, affichée telle quelle.
 *
 * Pour l'activer quand le backend aura livré les routes (contrat validé) :
 * - passer MEMOIRES_SERVER_READY à `true`, ou
 * - lancer Vite avec VITE_API_ACTIVE="memoires".
 *
 * Contrat : docs/contrat-api-interfaces-15-16.md
 */
export const MEMOIRES_SERVER_READY = false;

export type StatutMemoire = "a_verifier" | "publie" | "depublie" | "archive";
export type Acces = "normal" | "confidentiel" | "embargo";
export type EtatChamp = "detecte" | "incertain" | "vide" | "corrige";
export type ActionStatut = "depublier" | "republier" | "archiver" | "restaurer";
export type ChampFiche = "theme" | "auteurs" | "encadrants" | "annee" | "filiere" | "resume";

/** Zone lue sur la page de garde : [x, y, largeur, hauteur], en fraction de la page (0 à 1). */
export type Zone = [number, number, number, number];

export type Filiere = { code: string; libelle: string; affichage: string };
export type References = { filieres: Filiere[]; annees: number[] };

/** Fiche telle que saisie, envoyée au serveur. `filiere` est le code de la filière. */
export type Fiche = {
  theme: string;
  auteurs: string[];
  encadrants: string[];
  annee: number | null;
  filiere: string | null;
  resume: string;
};

export type AccesMemoire = { acces: Acces; embargo_until: string | null };

/** Fiche envoyée lors d'une revue : avec l'accès et la liste des champs corrigés. */
export type FicheRevue = Fiche & AccesMemoire & { corriges: ChampFiche[] };

export type ChampRevue = {
  valeur: string | number | string[] | null;
  etat: EtatChamp;
  message: string | null;
  zone: Zone | null;
};

export type MemoireProche = {
  id: number;
  theme: string;
  auteurs: string[];
  encadrants: string[];
  annee: number | null;
  filiere: Filiere | null;
  resume: string;
};

export type Revue = AccesMemoire & {
  id: number;
  status: StatutMemoire;
  /** `non_reconnu` : la lecture automatique a échoué, l'écran passe en saisie manuelle. */
  traitement: "termine" | "non_reconnu";
  /** Aide à la revue uniquement (0 à 1), jamais une décision. */
  confiance: number | null;
  page_garde: { url: string } | null;
  doublon: MemoireProche | null;
  champs: Record<ChampFiche, ChampRevue>;
};

export type DocumentPdf = { nom: string; pages: number; taille_octets: number };

export type Memoire = AccesMemoire & {
  id: number;
  theme: string;
  auteurs: string[];
  encadrants: string[];
  annee: number | null;
  filiere: Filiere | null;
  resume: string;
  status: StatutMemoire;
  pdf: DocumentPdf;
};

/**
 * Résultat de la recherche par page (interface 7).
 * CONTRAT À VALIDER avec le backend : route, nom du champ de fichier et forme de la réponse.
 * `memoire` est null quand aucun mémoire ne correspond à la page.
 */
export type ResultatRecherchePage = { memoire: MemoireProche | null; travaux_proches: MemoireProche[] };

export const MEMOIRES_ENDPOINTS = {
  references: "/references",
  recherchePage: "/memoires/recherche-page",
  revue: (id: string) => `/memoires/${id}/revue`,
  publier: (id: string) => `/memoires/${id}/publier`,
  refuser: (id: string) => `/memoires/${id}/refuser`,
  creer: "/memoires",
  memoire: (id: string) => `/memoires/${id}`,
  pdf: (id: string) => `/memoires/${id}/pdf`,
  acces: (id: string) => `/memoires/${id}/acces`,
  statut: (id: string, action: ActionStatut) => `/memoires/${id}/${action}`,
} as const;

export type MemoiresService = {
  references: () => Promise<References>;
  lireRevue: (id: string) => Promise<Revue>;
  enregistrerBrouillon: (id: string, fiche: FicheRevue) => Promise<Revue>;
  publier: (id: string, fiche: FicheRevue, confirmerDoublon: boolean) => Promise<Memoire>;
  refuser: (id: string, motif: string) => Promise<void>;
  creerManuellement: (fiche: FicheRevue, pdf: File, publier: boolean) => Promise<Memoire>;
  lireMemoire: (id: string) => Promise<Memoire>;
  modifierFiche: (id: string, fiche: Fiche) => Promise<Memoire>;
  remplacerPdf: (id: string, pdf: File) => Promise<Memoire>;
  modifierAcces: (id: string, acces: AccesMemoire) => Promise<Memoire>;
  changerStatut: (id: string, action: ActionStatut) => Promise<Memoire>;
  rechercherParPage: (page: File) => Promise<ResultatRecherchePage>;
  telechargerPdf: (id: string) => Promise<Blob>;
};

export const NOT_IMPLEMENTED = "not_implemented";

export function isMemoiresServerReady(): boolean {
  if (demoMode) return true;
  const raw = (import.meta.env.VITE_API_ACTIVE as string | undefined) ?? "";
  return MEMOIRES_SERVER_READY || raw.split(",").map((s) => s.trim()).includes("memoires");
}

function notImplemented(): ApiError {
  return new ApiError(501, {
    code: NOT_IMPLEMENTED,
    message: "La gestion des mémoires n'est pas encore disponible côté serveur. Aucune modification n'a été enregistrée.",
  });
}

export function isNotImplemented(err: unknown): boolean {
  return err instanceof ApiError && err.code === NOT_IMPLEMENTED;
}

async function guarded<T>(call: () => Promise<T>): Promise<T> {
  if (!isMemoiresServerReady()) throw notImplemented();
  try {
    return await call();
  } catch (err) {
    // 404 générique (route absente) ou 405 : on n'affiche pas un message technique.
    if (err instanceof ApiError && (err.status === 405 || (err.status === 404 && ["http_error", "server_error"].includes(err.code)))) {
      throw notImplemented();
    }
    throw err;
  }
}

function formulaire(champs: Record<string, File | string>): FormData {
  const f = new FormData();
  Object.entries(champs).forEach(([k, v]) => f.append(k, v));
  return f;
}

export const memoiresApi: MemoiresService = {
  references: () => guarded(() => api<References>(MEMOIRES_ENDPOINTS.references)),
  lireRevue: (id) => guarded(() => api<Revue>(MEMOIRES_ENDPOINTS.revue(id))),
  enregistrerBrouillon: (id, fiche) => guarded(() => api<Revue>(MEMOIRES_ENDPOINTS.revue(id), { method: "PUT", json: fiche })),
  publier: (id, fiche, confirmerDoublon) =>
    guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.publier(id), { method: "POST", json: { fiche, confirmer_doublon: confirmerDoublon } })),
  refuser: (id, motif) => guarded(() => api<void>(MEMOIRES_ENDPOINTS.refuser(id), { method: "POST", json: { motif } })),
  creerManuellement: (fiche, pdf, publier) =>
    guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.creer, {
      method: "POST",
      body: formulaire({ pdf, fiche: JSON.stringify(fiche), publier: String(publier) }),
    })),
  lireMemoire: (id) => guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.memoire(id))),
  modifierFiche: (id, fiche) => guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.memoire(id), { method: "PATCH", json: fiche })),
  remplacerPdf: (id, pdf) => guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.pdf(id), { method: "PUT", body: formulaire({ pdf }) })),
  modifierAcces: (id, acces) => guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.acces(id), { method: "PUT", json: acces })),
  changerStatut: (id, action) => guarded(() => api<Memoire>(MEMOIRES_ENDPOINTS.statut(id, action), { method: "POST" })),
  rechercherParPage: (page) => guarded(() => api<ResultatRecherchePage>(MEMOIRES_ENDPOINTS.recherchePage, { method: "POST", body: formulaire({ page }) })),
  telechargerPdf: (id) => guarded(async () => {
    if (demoMode) return new Blob(["%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n4 0 obj<</Length 66>>stream\nBT /F1 18 Tf 72 720 Td (MNEMIA - Document de demonstration) Tj ET\nendstream endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"], { type: "application/pdf" });
    const headers = new Headers();
    const token = import.meta.env.VITE_AUTH_V1 === "true" ? null : tokenStore.get();
    if (token) headers.set("Authorization", `Bearer ${token}`);
    const response = await fetch(`/api${MEMOIRES_ENDPOINTS.pdf(id)}`, {
      headers,
      credentials: "same-origin",
      cache: "no-store",
    });
    if (!response.ok) {
      let detail: ApiDetail | null = null;
      try {
        const body = await response.json() as { detail?: ApiDetail };
        detail = body.detail ?? null;
      } catch { /* La réponse peut être vide ou non JSON. */ }
      throw new ApiError(response.status, detail ?? {
        code: "http_error",
        message: response.status === 404 ? "Document introuvable." : "Le document PDF n'a pas pu être chargé.",
      });
    }
    const type = response.headers.get("content-type") ?? "";
    if (!type.includes("application/pdf")) {
      throw new ApiError(502, { code: "invalid_document", message: "Le serveur n'a pas renvoyé un document PDF valide." });
    }
    return response.blob();
  }),
};
