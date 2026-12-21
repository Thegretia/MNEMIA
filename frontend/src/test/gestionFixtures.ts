/** DONNÉES DE TEST UNIQUEMENT (écrans des tâches 13 et 14). Noms volontairement fictifs. */
import type { User } from "../api/auth";
import type { Fiche, ListeFiches } from "../services/memoires";

export const staffUser: User = {
  id: 3, full_name: "Personnel Test Gamma", email: "personnel.test@example.test", profile: "enseignant",
  identifier: "", roles: ["personnel"], status: "active",
};

/** Fichier d'un lot, au format du serveur (backend/schemas/imports.py, ImportFileRead). */
export type FichierServeur = {
  job_id: string; document_id: string; memory_id: string | null; filename: string;
  document_status: "received" | "ready" | "rejected" | "archived";
  status: "queued" | "running" | "succeeded" | "not_recognized" | "failed" | "cancelled";
  progress: number; pdf_pages: number | null; error_code: string | null; error_message: string | null;
};

export const fichier = (over: Partial<FichierServeur> = {}): FichierServeur => ({
  job_id: "job-1", document_id: "doc-1", memory_id: "12", filename: "memoire-test.pdf", document_status: "ready",
  status: "succeeded", progress: 100, pdf_pages: 40, error_code: null, error_message: null, ...over,
});

/** Lot au format du serveur (ImportBatchRead). */
export const lot = (files: FichierServeur[], status = "completed") => ({
  id: "lot-1", status, total_files: files.length, processed_files: files.length,
  succeeded_files: files.filter((f) => f.status === "succeeded").length,
  failed_files: files.filter((f) => f.status !== "succeeded").length, progress: 100,
  created_at: "2026-12-15T10:00:00+00:00", started_at: null, finished_at: null, files,
});

export const fiche = (over: Partial<Fiche> = {}): Fiche => ({
  id: 12, theme: "Thème de test", auteurs: ["Auteur Test"], encadrants: ["Encadrant Test"], annee: 2025, filiere: null,
  status: "a_verifier", acces: "normal", embargo_until: null, created_at: "2026-12-15T10:00:00", ...over,
});

export const liste = (items: Fiche[]): ListeFiches => ({
  items, total: items.length, page: 1, page_size: 20,
  counts: { a_verifier: 3, publie: 2, depublie: 1, archive: 0, total: 6 },
});
