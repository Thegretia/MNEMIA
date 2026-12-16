import type { Profile, Role } from "../api/auth";

const ROLE_LABELS: Record<Role, string> = {
  etudiant: "Étudiant(e)",
  enseignant: "Enseignant(e)",
  personnel: "Personnel administratif",
  admin: "Administrateur",
};

const STATUS_LABELS: Record<string, string> = {
  active: "Actif",
  pending: "En attente de validation",
  disabled: "Désactivé",
};

/** Un compte peut cumuler plusieurs rôles : un libellé par rôle, dans l'ordre fourni par le serveur. */
export const roleLabels = (roles: Role[]) => roles.map((r) => ROLE_LABELS[r] ?? r);
export const statusLabel = (status: string) => STATUS_LABELS[status] ?? status;
export const identifierLabel = (profile: Profile) => (profile === "etudiant" ? "Matricule" : "Grade");
