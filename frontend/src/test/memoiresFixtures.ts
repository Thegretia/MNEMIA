/**
 * DONNÉES DE TEST UNIQUEMENT. Ce fichier n'est importé que par des fichiers *.test.tsx.
 * Mémoires fictifs : ils n'entrent jamais dans le build.
 */
import type { Memoire, References, Revue } from "../api/memoires";

export const references: References = {
  filieres: [
    { code: "GL", libelle: "Génie Logiciel", affichage: "Génie Logiciel" },
    { code: "SDIA", libelle: "Science des données et IA", affichage: "SDIA" },
  ],
  annees: [2026, 2025],
};

const vide = { message: null, zone: null };

export const revueDoublon: Revue = {
  id: 1, status: "a_verifier", traitement: "termine", confiance: 0.78,
  page_garde: { url: "data:image/png;base64,AAAA" },
  doublon: {
    id: 6, theme: "Thème déjà publié", auteurs: ["Auteur Test Alpha"], encadrants: ["Encadrant Test Beta"],
    annee: 2025, filiere: references.filieres[1], resume: "",
  },
  champs: {
    theme: { valeur: "Thème de test détecté", etat: "detecte", message: null, zone: [0.1, 0.3, 0.8, 0.1] },
    auteurs: { valeur: ["Auteur Test Alpha"], etat: "detecte", message: null, zone: [0.3, 0.5, 0.4, 0.05] },
    encadrants: { valeur: ["Encadrant Test Btea"], etat: "incertain", message: "Lecture incertaine : vérifiez l'orthographe du nom.", zone: null },
    annee: { valeur: 2026, etat: "detecte", ...vide },
    filiere: { valeur: null, etat: "vide", ...vide },
    resume: { valeur: "", etat: "vide", message: "Aucune section « Résumé » trouvée dans le PDF : le champ reste vide.", zone: null },
  },
  acces: "normal", embargo_until: null,
};

export const revueNonReconnue: Revue = {
  ...revueDoublon, id: 2, traitement: "non_reconnu", confiance: null, doublon: null,
  champs: {
    theme: { valeur: "", etat: "vide", ...vide }, auteurs: { valeur: [], etat: "vide", ...vide },
    encadrants: { valeur: [], etat: "vide", ...vide }, annee: { valeur: null, etat: "vide", ...vide },
    filiere: { valeur: null, etat: "vide", ...vide }, resume: { valeur: "", etat: "vide", ...vide },
  },
};

export const memoirePublie: Memoire = {
  id: 3, theme: "Thème de test publié", auteurs: ["Auteur Test Gamma"], encadrants: ["Encadrant Test Delta"],
  annee: 2025, filiere: references.filieres[0], resume: "Résumé de test.", status: "publie",
  acces: "embargo", embargo_until: "2999-06-30",
  pdf: { nom: "memoire_test.pdf", pages: 62, taille_octets: 2_700_000 },
};

export const memoireArchive: Memoire = { ...memoirePublie, id: 4, status: "archive", acces: "normal", embargo_until: null };
