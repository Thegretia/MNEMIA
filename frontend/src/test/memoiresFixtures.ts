/**
 * DONNÉES DE TEST UNIQUEMENT. Ce fichier n'est importé que par des fichiers *.test.tsx.
 * Mémoires fictifs : ils n'entrent jamais dans le build.
 */
import type { References } from "../api/memoires";

export const references: References = {
  filieres: [
    { code: "GL", libelle: "Génie Logiciel", affichage: "Génie Logiciel" },
    { code: "SDIA", libelle: "Science des données et IA", affichage: "SDIA" },
  ],
  annees: [2026, 2025],
};

/** Fiches au format de GET /api/v1/staff/memories/{id}. */
export const ficheDoublon = {
  id: "6", theme: "Thème déjà publié", abstract: null, year: 2025, program_code: "SDIA",
  authors: ["Auteur Test Alpha"], supervisors: ["Encadrant Test Beta"], publication_status: "published", review_status: "approved",
  access_level: "normal", embargo_until: null, reviewed_by_id: null, missing_fields: ["abstract"],
};

export const ficheAVerifier = {
  ...ficheDoublon, id: "1", theme: "Thème de test détecté", year: 2026, program_code: null, supervisors: ["Encadrant Test Btea"],
  publication_status: "needs_review", review_status: "not_reviewed", missing_fields: ["program_code", "abstract"],
};

export const ficheVide = {
  ...ficheAVerifier, id: "2", theme: null, year: null, authors: [], supervisors: [],
  missing_fields: ["theme", "authors", "supervisors", "year", "program_code", "abstract"],
};

export const fichePubliee = {
  ...ficheDoublon, id: "3", theme: "Thème de test publié", abstract: "Résumé de test.", program_code: "GL",
  access_level: "embargoed", embargo_until: "2999-06-30", missing_fields: [],
};

export const ficheArchivee = { ...fichePubliee, id: "4", publication_status: "archived", access_level: "normal", embargo_until: null };

/** La même fiche, telle que la route publique GET /api/v1/memoires/{id} la renvoie (MemoryItem). */
type FicheTest = {
  id: string; theme: string | null; abstract: string | null; year: number | null; program_code: string | null;
  authors: string[]; supervisors: string[]; publication_status: string; access_level: string; embargo_until: string | null;
};
export const catalogue = (f: FicheTest) => ({
  id: f.id, theme: f.theme, resume: f.abstract, annee: f.year,
  filiere: f.program_code ? { code: f.program_code, libelle: f.program_code, affichage: f.program_code } : null,
  auteurs: f.authors, encadrants: f.supervisors,
  status: ({ needs_review: "a_verifier", published: "publie", unpublished: "depublie", archived: "archive" } as Record<string, string>)[f.publication_status],
  acces: ({ normal: "normal", confidential: "confidentiel", embargoed: "embargo" } as Record<string, string>)[f.access_level],
  embargo_until: f.embargo_until, created_at: "2026-12-15T10:00:00Z", pdf_url: null,
});
