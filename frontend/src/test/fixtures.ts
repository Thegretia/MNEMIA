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

const CODES = { etudiant: "student", enseignant: "teacher", personnel: "admin_staff", admin: "administrator" } as const;
const codes = (u: User) => u.roles.map((r) => CODES[r]);

/** Réponse de GET /api/v1/auth/me, au format du backend. */
export const session = (u: User) => ({ id: String(u.id), full_name: u.full_name, email: u.email, account_status: u.status, roles: codes(u) });

/** Réponse de GET /api/v1/profile, au format du backend. */
export const profil = (u: User) => ({
  ...session(u), matricule: u.profile === "etudiant" ? u.identifier : null, grade: u.profile === "enseignant" ? u.identifier : null,
});
