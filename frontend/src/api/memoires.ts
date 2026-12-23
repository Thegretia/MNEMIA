import { api, ApiError, isMissingRoute, renameFields, signalerSessionExpiree } from "./client";

/**
 * Service des interfaces 15 « Revue de fiche » et 16 « Modification d'un mémoire »
 * (personnel administratif et administrateur).
 *
 * Routes du backend : /api/v1/staff/memories (fiche, vérification, accès, publication) et /api/v1/references.
 * Le backend parle anglais (theme, abstract, year…) : ce fichier traduit dans les deux sens, les écrans n'ont pas à le savoir.
 *
 * Pas encore fourni par le backend : le nombre de pages du PDF, l'image de la page de garde,
 * l'indice de confiance et les zones lues.
 */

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

/** Résultat de la recherche par page (interface 7). `memoire` est null quand aucun mémoire ne correspond à la page. */
export type ResultatRecherchePage = { memoire: MemoireProche | null; travaux_proches: MemoireProche[] };

const FICHES = "/v1/staff/memories";
export const MEMOIRES_ENDPOINTS = {
  references: "/v1/references",
  recherchePage: "/v1/recherche/page",
  /** Fiche du catalogue (tout compte connecté, selon ses droits ; le personnel voit tous les statuts). */
  memoire: (id: string) => `/v1/memoires/${id}`,
  lecturePdf: (id: string) => `/v1/memoires/${id}/pdf`,
  creer: FICHES,
  fiche: (id: string) => `${FICHES}/${id}`,
  pdf: (id: string) => `${FICHES}/${id}/pdf`,
  doublons: (id: string) => `${FICHES}/${id}/duplicates`,
  decision: (id: string) => `${FICHES}/${id}/review`,
  acces: (id: string) => `${FICHES}/${id}/access`,
  statut: (id: string, action: ActionStatut) =>
    `${FICHES}/${id}/${{ depublier: "unpublish", republier: "publish", archiver: "archive", restaurer: "restore" }[action]}`,
} as const;

export type MemoiresService = {
  references: () => Promise<References>;
  lireRevue: (id: string) => Promise<Revue>;
  enregistrerBrouillon: (id: string, fiche: FicheRevue) => Promise<Revue>;
  publier: (id: string, fiche: FicheRevue, confirmerDoublon: boolean) => Promise<Memoire>;
  refuser: (id: string, motif: string) => Promise<void>;
  creerManuellement: (fiche: FicheRevue, pdf: File, publier: boolean, confirmerDoublon?: boolean) => Promise<Memoire>;
  lireMemoire: (id: string) => Promise<Memoire>;
  modifierFiche: (id: string, fiche: Fiche) => Promise<Memoire>;
  remplacerPdf: (id: string, pdf: File) => Promise<Memoire>;
  modifierAcces: (id: string, acces: AccesMemoire) => Promise<Memoire>;
  changerStatut: (id: string, action: ActionStatut, confirmerDoublon?: boolean) => Promise<Memoire>;
  rechercherParPage: (page: File) => Promise<ResultatRecherchePage>;
  /** PDF complet pour le lecteur (interface 9). */
  telechargerPdf: (id: string, signal?: AbortSignal) => Promise<Blob>;
};

export const NOT_IMPLEMENTED = "not_implemented";

function notImplemented(message = "La gestion des mémoires n'est pas encore disponible côté serveur. Aucune modification n'a été enregistrée."): ApiError {
  return new ApiError(501, { code: NOT_IMPLEMENTED, message });
}

export function isNotImplemented(err: unknown): boolean {
  return err instanceof ApiError && err.code === NOT_IMPLEMENTED;
}

function formulaire(champs: Record<string, File | string>): FormData {
  const f = new FormData();
  Object.entries(champs).forEach(([k, v]) => f.append(k, v));
  return f;
}

/* ---------- Traduction backend <-> écrans ---------- */

type FicheServeur = {
  id: string;
  theme: string | null;
  abstract: string | null;
  year: number | null;
  program_code: string | null;
  authors: string[];
  supervisors: string[];
  publication_status: "needs_review" | "published" | "unpublished" | "archived";
  review_status: "not_reviewed" | "approved" | "needs_correction" | "rejected";
  access_level: "normal" | "confidential" | "embargoed";
  embargo_until: string | null;
  missing_fields: string[];
};

const STATUTS = { needs_review: "a_verifier", published: "publie", unpublished: "depublie", archived: "archive" } as const;
const ACCES = { normal: "normal", confidential: "confidentiel", embargoed: "embargo" } as const;
const ACCES_SERVEUR = { normal: "normal", confidentiel: "confidential", embargo: "embargoed" } as const;
const CHAMPS_SERVEUR: Record<ChampFiche, string> = {
  theme: "theme", auteurs: "authors", encadrants: "supervisors", annee: "year", filiere: "program_code", resume: "abstract",
};
const CHAMPS_ECRAN = Object.fromEntries(Object.entries(CHAMPS_SERVEUR).map(([ecran, serveur]) => [serveur, ecran]));

// L'identifiant est un UUID ; les écrans l'ont typé `number` mais ne font que le recopier dans une adresse.
const idEcran = (id: string) => id as unknown as number;

const versAcces = (f: FicheServeur): AccesMemoire => ({ acces: ACCES[f.access_level], embargo_until: f.embargo_until });

const versMemoire = (f: FicheServeur): Memoire => ({
  id: idEcran(f.id),
  theme: f.theme ?? "",
  auteurs: f.authors,
  encadrants: f.supervisors,
  annee: f.year,
  filiere: f.program_code ? { code: f.program_code, libelle: f.program_code, affichage: f.program_code } : null,
  resume: f.abstract ?? "",
  status: STATUTS[f.publication_status],
  ...versAcces(f),
  pdf: { nom: "Informations du PDF non fournies par le serveur", pages: 0, taille_octets: 0 },
});

function versRevue(f: FicheServeur, doublon: FicheServeur | null): Revue {
  const champ = (cle: ChampFiche, valeur: ChampRevue["valeur"]): ChampRevue => ({
    valeur, etat: f.missing_fields.includes(CHAMPS_SERVEUR[cle]) ? "vide" : "detecte", message: null, zone: null,
  });
  return {
    id: idEcran(f.id),
    status: STATUTS[f.publication_status],
    traitement: "termine",
    confiance: null,
    page_garde: null,
    doublon: doublon && versMemoire(doublon),
    champs: {
      theme: champ("theme", f.theme),
      auteurs: champ("auteurs", f.authors),
      encadrants: champ("encadrants", f.supervisors),
      annee: champ("annee", f.year),
      filiere: champ("filiere", f.program_code),
      resume: champ("resume", f.abstract),
    },
    ...versAcces(f),
  };
}

/** Fiche du catalogue (GET /api/v1/memoires/{id}). */
type FicheCatalogue = {
  id: string;
  theme: string | null;
  resume: string | null;
  annee: number | null;
  filiere: Filiere | null;
  auteurs: string[];
  encadrants: string[];
  status: StatutMemoire;
  acces: Acces;
  embargo_until: string | null;
  pdf_url: string | null;
};

const versMemoireProche = (f: FicheCatalogue): MemoireProche => ({
  id: idEcran(f.id), theme: f.theme ?? "", auteurs: f.auteurs, encadrants: f.encadrants,
  annee: f.annee, filiere: f.filiere, resume: f.resume ?? "",
});

/**
 * Nom et taille du PDF : le backend ne les donne pas dans la fiche, on lit donc le premier octet du PDF
 * (la route vérifie les droits et renvoie nom et taille totale dans ses en-têtes). Le nombre de pages reste inconnu.
 */
async function lirePdf(url: string): Promise<DocumentPdf | null> {
  try {
    const res = await fetch(url, { headers: { Range: "bytes=0-0" }, credentials: "same-origin", cache: "no-store" });
    void res.body?.cancel();
    if (!res.ok) return null;
    const taille = Number(res.headers.get("Content-Range")?.split("/")[1] ?? res.headers.get("Content-Length") ?? 0);
    const disposition = res.headers.get("Content-Disposition") ?? "";
    const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1];
    const nom = utf8 ? decodeURIComponent(utf8) : /filename="([^"]+)"/i.exec(disposition)?.[1] ?? "memoire.pdf";
    return { nom, pages: 0, taille_octets: taille };
  } catch {
    return null;
  }
}

const SANS_PDF: DocumentPdf = { nom: "Aucun PDF disponible", pages: 0, taille_octets: 0 };

async function lireMemoire(id: string): Promise<Memoire> {
  const f = await api<FicheCatalogue>(MEMOIRES_ENDPOINTS.memoire(id));
  const pdf = f.pdf_url ? await lirePdf(f.pdf_url) : null;
  return { ...versMemoireProche(f), status: f.status, acces: f.acces, embargo_until: f.embargo_until, pdf: pdf ?? SANS_PDF };
}

const lireMemoireProche = async (id: string) => versMemoireProche(await api<FicheCatalogue>(MEMOIRES_ENDPOINTS.memoire(id)));

/* ---------- Appels ---------- */

async function guarded<T>(call: () => Promise<T>): Promise<T> {
  try {
    return await call();
  } catch (err) {
    if (isMissingRoute(err)) throw notImplemented();
    throw renameFields(err, CHAMPS_ECRAN);
  }
}

const lire = (id: string) => api<FicheServeur>(MEMOIRES_ENDPOINTS.fiche(id));

const corpsFiche = (f: Fiche) => ({
  // Le backend refuse un thème vide : dans un brouillon, il reste inchangé.
  theme: f.theme || undefined, abstract: f.resume || null, year: f.annee, program_code: f.filiere,
  authors: f.auteurs, supervisors: f.encadrants,
});

const modifier = (id: string, f: Fiche) => api<FicheServeur>(MEMOIRES_ENDPOINTS.fiche(id), { method: "PATCH", json: corpsFiche(f) });

const envoyerPdf = (id: string, pdf: File) => api(MEMOIRES_ENDPOINTS.pdf(id), { method: "PUT", body: formulaire({ file: pdf }) });

const changerAcces = (id: string, a: AccesMemoire) =>
  api(MEMOIRES_ENDPOINTS.acces(id), {
    method: "PATCH",
    json: { access_level: ACCES_SERVEUR[a.acces], embargo_until: a.acces === "embargo" ? a.embargo_until : null },
  });

/** Enregistre la fiche, puis l'accès s'il a changé (deux routes distinctes côté backend). */
async function enregistrer(id: string, fiche: FicheRevue): Promise<FicheServeur> {
  const f = await modifier(id, fiche);
  const actuel = versAcces(f);
  if (fiche.acces === actuel.acces && (fiche.acces !== "embargo" || fiche.embargo_until === actuel.embargo_until)) return f;
  await changerAcces(id, fiche);
  return lire(id);
}

async function lireRevue(id: string, fiche?: FicheServeur): Promise<Revue> {
  const f = fiche ?? (await lire(id));
  if (f.publication_status !== "needs_review") return versRevue(f, null);
  const [premier] = await api<{ id: string }[]>(MEMOIRES_ENDPOINTS.doublons(id));
  return versRevue(f, premier ? await lire(premier.id) : null);
}

const decider = (id: string, status: "approved" | "rejected", comment: string | null = null) =>
  api(MEMOIRES_ENDPOINTS.decision(id), { method: "POST", json: { status, comment } });

/** Le backend ne publie qu'une fiche approuvée : publier vaut approbation par la personne qui publie. */
async function approuverEtPublier(id: string, confirmerDoublon: boolean): Promise<void> {
  await decider(id, "approved");
  try {
    await api(MEMOIRES_ENDPOINTS.statut(id, "republier"), { method: "POST", json: { confirm_duplicate: confirmerDoublon } });
  } catch (err) {
    if (err instanceof ApiError && err.status === 409 && "duplicates" in err.detail) {
      throw new ApiError(409, { ...err.detail, code: "doublon_probable" });
    }
    throw err;
  }
}

export const memoiresApi: MemoiresService = {
  references: () => guarded(() => api<References>(MEMOIRES_ENDPOINTS.references)),
  lireRevue: (id) => guarded(() => lireRevue(id)),
  enregistrerBrouillon: (id, fiche) => guarded(async () => lireRevue(id, await enregistrer(id, fiche))),
  publier: (id, fiche, confirmerDoublon) =>
    guarded(async () => {
      const f = await enregistrer(id, fiche);
      await approuverEtPublier(id, confirmerDoublon);
      return { ...versMemoire(f), status: "publie" };
    }),
  refuser: (id, motif) => guarded(async () => { await decider(id, "rejected", motif || null); }),
  creerManuellement: (fiche, pdf, publier, confirmerDoublon = false) =>
    guarded(async () => {
      const cree = await api<FicheServeur>(MEMOIRES_ENDPOINTS.creer, { method: "POST", json: corpsFiche(fiche) });
      await envoyerPdf(cree.id, pdf);
      if (fiche.acces !== "normal") await changerAcces(cree.id, fiche);
      if (publier) {
        try {
          await approuverEtPublier(cree.id, confirmerDoublon);
        } catch (err) {
          // La fiche existe déjà : on donne son identifiant pour que l'écran s'y rende au lieu d'en recréer une.
          if (err instanceof ApiError && err.code === "doublon_probable") throw new ApiError(err.status, { ...err.detail, fiche_id: cree.id });
          throw err;
        }
      }
      return { ...versMemoire(cree), status: publier ? "publie" : "a_verifier" };
    }),
  lireMemoire: (id) => guarded(() => lireMemoire(id)),
  modifierFiche: (id, fiche) => guarded(async () => { await modifier(id, fiche); return lireMemoire(id); }),
  remplacerPdf: (id, pdf) => guarded(async () => { await envoyerPdf(id, pdf); return lireMemoire(id); }),
  modifierAcces: (id, acces) => guarded(async () => { await changerAcces(id, acces); return lireMemoire(id); }),
  changerStatut: (id, action, confirmerDoublon = false) =>
    guarded(async () => {
      if (action === "republier") await approuverEtPublier(id, confirmerDoublon);
      else await api(MEMOIRES_ENDPOINTS.statut(id, action), { method: "POST" });
      return lireMemoire(id);
    }),
  rechercherParPage: (page) =>
    guarded(async () => {
      let reponse: { resultats: { id: string }[] };
      try {
        reponse = await api(MEMOIRES_ENDPOINTS.recherchePage, { method: "POST", body: formulaire({ fichier: page }) });
      } catch (err) {
        // 422 : rien n'a pu être lu sur la page.
        if (err instanceof ApiError && err.status === 422) throw new ApiError(422, { ...err.detail, code: "page_illisible" });
        throw err;
      }
      // Le backend ne renvoie que l'identifiant, le thème et l'année : on lit chaque fiche (5 au plus).
      const [memoire = null, ...travaux_proches] = await Promise.all(reponse.resultats.map((r) => lireMemoireProche(r.id)));
      return { memoire, travaux_proches };
    }),
  telechargerPdf: (id, signal) =>
    guarded(async () => {
      // Route du catalogue : elle vérifie les droits du compte connecté (cookie de session) et l'embargo.
      let res: Response;
      try {
        res = await fetch(`/api${MEMOIRES_ENDPOINTS.lecturePdf(id)}`, { credentials: "same-origin", cache: "no-store", signal });
      } catch (err) {
        if (signal?.aborted) throw err; // navigation ou changement de mémoire : ce n'est pas une panne réseau
        throw new ApiError(0, { code: "network", message: "Connexion perdue. Vérifiez votre connexion internet puis réessayez." });
      }
      if (!res.ok) {
        if (res.status === 401) signalerSessionExpiree();
        // Corps JSON du backend ou vide : le message reste compréhensible dans les deux cas.
        const detail = await res.json().then((b: { detail?: unknown }) => b.detail).catch(() => null);
        const message = typeof detail === "string" && detail !== "Not Found" ? detail
          : detail && typeof detail === "object" && "message" in detail ? String((detail as { message: unknown }).message)
          : res.status === 404 ? "Document introuvable." : "Le document PDF n'a pas pu être chargé.";
        throw new ApiError(res.status, { code: res.status === 404 && detail === "Not Found" ? "http_error" : "pdf_error", message });
      }
      if (!(res.headers.get("content-type") ?? "").includes("application/pdf")) {
        throw new ApiError(502, { code: "invalid_document", message: "Le serveur n'a pas renvoyé un document PDF valide." });
      }
      return res.blob();
    }),
};
