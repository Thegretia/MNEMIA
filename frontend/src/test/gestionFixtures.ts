/** DONNÉES DE TEST UNIQUEMENT (écrans des tâches 13 et 14). Noms volontairement fictifs. */
import type { User } from "../api/auth";
import type { FichierImporte, Lot } from "../services/imports";
import type { Fiche, ListeFiches } from "../services/memoires";

export const staffUser: User = {
  id: 3, full_name: "Personnel Test Gamma", email: "personnel.test@example.test", profile: "enseignant",
  identifier: "", roles: ["personnel"], status: "active",
};

export const fichier = (over: Partial<FichierImporte> = {}): FichierImporte => ({
  id: 1, filename: "memoire-test.pdf", size_bytes: 2048, status: "termine", progress: 100, message: "", memoire_id: 12, ...over,
});

export const lot = (files: FichierImporte[]): Lot => {
  const counts = { recu: 0, en_attente: 0, en_cours: 0, termine: 0, non_reconnu: 0, echoue: 0 };
  files.forEach((f) => { counts[f.status] += 1; });
  return {
    id: 1, created_at: "2026-12-15T10:00:00", total: files.length, rejected: [], files, counts,
    finished: files.every((f) => ["termine", "non_reconnu", "echoue"].includes(f.status)),
  };
};

export const fiche = (over: Partial<Fiche> = {}): Fiche => ({
  id: 12, theme: "Thème de test", auteurs: ["Auteur Test"], encadrants: ["Encadrant Test"], annee: 2025, filiere: null,
  status: "a_verifier", acces: "normal", embargo_until: null, doublon_probable: false, created_at: "2026-12-15T10:00:00", ...over,
});

export const liste = (items: Fiche[]): ListeFiches => ({
  items, total: items.length, page: 1, page_size: 20,
  counts: { a_verifier: 3, publie: 2, depublie: 1, archive: 0, total: 6 },
});
