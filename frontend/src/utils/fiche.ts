/**
 * Règles communes aux interfaces 15 (revue) et 16 (modification).
 * Le serveur DOIT refaire les mêmes contrôles : ceux-ci servent au retour immédiat.
 */
import type { Acces, ChampFiche, Fiche, Filiere } from "../api/memoires";

export const TAILLE_MAX_PDF = 50 * 1024 * 1024;
export const THEME_MAX = 300;
export const ANNEE_MIN = 1980;

export const CHAMPS_FICHE: ChampFiche[] = ["theme", "auteurs", "encadrants", "annee", "filiere", "resume"];

export const OPTIONS_ACCES: { valeur: Acces; libelle: string; aide: string }[] = [
  { valeur: "normal", libelle: "Accès normal", aide: "Lisible par tous les utilisateurs connectés." },
  { valeur: "confidentiel", libelle: "Confidentiel", aide: "Lecture et assistant réservés aux personnes autorisées." },
  { valeur: "embargo", libelle: "Sous embargo", aide: "Ni lisible ni interrogeable avant la date choisie." },
];

/** Valeurs du formulaire : l'année reste du texte tant qu'elle est en cours de saisie. */
export type ValeursFiche = {
  theme: string;
  auteurs: string[];
  encadrants: string[];
  annee: string;
  filiere: string;
  resume: string;
};

export const FICHE_VIDE: ValeursFiche = { theme: "", auteurs: [], encadrants: [], annee: "", filiere: "", resume: "" };

export type Erreurs = Partial<Record<ChampFiche | "embargo_until", string>>;

export function aujourdhui(maintenant = new Date()): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${maintenant.getFullYear()}-${p(maintenant.getMonth() + 1)}-${p(maintenant.getDate())}`;
}

export const anneeMax = (maintenant = new Date()) => maintenant.getFullYear() + 1;

/** Contrôles de la fiche. `complete` : publication ou fiche déjà publiée (tous les champs obligatoires). */
export function erreursFiche(f: Fiche, { complete }: { complete: boolean }): Erreurs {
  const e: Erreurs = {};
  if (complete) {
    if (!f.theme.trim()) e.theme = "Saisissez le thème du mémoire.";
    if (f.auteurs.length === 0) e.auteurs = "Ajoutez au moins un auteur.";
    if (f.encadrants.length === 0) e.encadrants = "Ajoutez au moins un encadrant.";
    if (!f.filiere) e.filiere = "Choisissez une filière.";
  }
  if (f.theme.trim().length > THEME_MAX) e.theme = `Le thème ne doit pas dépasser ${THEME_MAX} caractères.`;
  if (f.annee === null) {
    if (complete) e.annee = "Saisissez une année.";
  } else if (!Number.isInteger(f.annee)) {
    e.annee = "Saisissez une année valide.";
  } else if (f.annee < ANNEE_MIN || f.annee > anneeMax()) {
    e.annee = `L'année doit être comprise entre ${ANNEE_MIN} et ${anneeMax()}.`;
  }
  return e;
}

/** Contrôle de la date d'embargo : obligatoire et dans le futur. */
export function erreurEmbargo(acces: Acces, jusquau: string | null): string | null {
  if (acces !== "embargo") return null;
  if (!jusquau) return "Choisissez la date de fin d'embargo.";
  if (jusquau <= aujourdhui()) return "La date de fin d'embargo doit être dans le futur.";
  return null;
}

export function controlerPdf(fichier: File | undefined | null): string | null {
  if (!fichier) return "Choisissez un fichier.";
  const estPdf = fichier.type === "application/pdf" || fichier.name.toLowerCase().endsWith(".pdf");
  if (!estPdf) return "Le fichier doit être un PDF.";
  if (fichier.size === 0) return "Le fichier est vide.";
  if (fichier.size > TAILLE_MAX_PDF) return "Le fichier dépasse 50 Mo.";
  return null;
}

/** Normalise une liste de noms : espaces réduits, doublons (sans tenir compte de la casse) retirés. */
export function ajouterNoms(existants: string[], saisie: string): string[] {
  const resultat = [...existants];
  for (const brut of saisie.split(/[,;]/)) {
    const nom = brut.replace(/\s+/g, " ").trim();
    if (nom && !resultat.some((n) => n.toLowerCase() === nom.toLowerCase())) resultat.push(nom);
  }
  return resultat;
}

export function formaterTaille(octets: number): string {
  if (octets < 1024 * 1024) return `${Math.max(1, Math.round(octets / 1024))} Ko`;
  return `${(octets / (1024 * 1024)).toFixed(1).replace(".", ",")} Mo`;
}

export function formaterDate(iso: string | null): string {
  if (!iso) return "";
  const [a, m, j] = iso.split("-");
  return `${j}/${m}/${a}`;
}

export function memeValeur(a: string | string[], b: string | string[]): boolean {
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((v, i) => v === b[i]);
  return a === b;
}

/** Valeurs du formulaire à partir des données du serveur. */
export function versValeurs(m: {
  theme: string | null; auteurs: string[] | null; encadrants: string[] | null;
  annee: number | null; filiere: Filiere | string | null; resume: string | null;
}): ValeursFiche {
  return {
    theme: m.theme ?? "",
    auteurs: m.auteurs ?? [],
    encadrants: m.encadrants ?? [],
    annee: m.annee == null ? "" : String(m.annee),
    filiere: (typeof m.filiere === "string" ? m.filiere : m.filiere?.code) ?? "",
    resume: m.resume ?? "",
  };
}

/** Fiche envoyée au serveur à partir du formulaire. */
export function versFiche(v: ValeursFiche): Fiche {
  const annee = v.annee.trim();
  return {
    theme: v.theme.trim(),
    auteurs: v.auteurs,
    encadrants: v.encadrants,
    annee: annee === "" ? null : Number(annee),
    filiere: v.filiere || null,
    resume: v.resume.trim(),
  };
}
