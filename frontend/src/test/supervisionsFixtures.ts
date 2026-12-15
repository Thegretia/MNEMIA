/** DONNÉES DE TEST UNIQUEMENT (noms fictifs). Importé seulement par des fichiers *.test.ts(x). */
import type { SupervisedThesis } from "../api/supervisions";

export const theses: SupervisedThesis[] = [
  { id: 11, theme: "Thème de test A (année récente)", auteurs: ["Auteur Test Un"], annee: 2026, filiere: { code: "FIL1", libelle: "Filière de test 1" } },
  { id: 12, theme: "Thème de test B (année récente)", auteurs: ["Auteur Test Deux", "Auteur Test Trois"], annee: 2026, filiere: { code: "FIL2" } },
  { id: 13, theme: "Thème de test C (année ancienne)", auteurs: ["Auteur Test Quatre"], annee: 2024, filiere: { code: "FIL1" } },
  { id: 14, theme: "Thème de test D (sans année)", auteurs: [], annee: null, filiere: null },
];
