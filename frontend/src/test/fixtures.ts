/**
 * DONNÉES DE TEST UNIQUEMENT. Ce fichier n'est importé que par des fichiers *.test.tsx.
 * Les noms sont volontairement fictifs et ne reprennent ni les maquettes ni des personnes réelles.
 */
import type { User } from "../api/auth";

export const studentUser: User = {
  id: 1, full_name: "Etudiant Test Alpha", email: "etudiant.test@example.test", profile: "etudiant",
  identifier: "MAT-TEST-001", roles: ["etudiant"], status: "active",
};

export const teacherUser: User = {
  id: 2, full_name: "Enseignant Test Beta", email: "enseignant.test@example.test", profile: "enseignant",
  identifier: "Grade de test", roles: ["enseignant"], status: "active",
};
