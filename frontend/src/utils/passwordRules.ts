/**
 * Règle de mot de passe DÉJÀ appliquée par le backend (backend/app/schemas.py, RegisterIn) :
 * 8 à 72 caractères, au moins une lettre et un chiffre. Aucune règle supplémentaire n'est inventée ;
 * le serveur reste l'autorité et ses messages sont affichés tels quels.
 */
export const PASSWORD_MIN = 8;
export const PASSWORD_MAX = 72;

export function passwordProblem(p: string): string | null {
  if (p.length < PASSWORD_MIN) return `Au moins ${PASSWORD_MIN} caractères.`;
  if (p.length > PASSWORD_MAX) return `${PASSWORD_MAX} caractères au maximum.`;
  if (!/[A-Za-z]/.test(p) || !/\d/.test(p)) return "Utilisez au moins une lettre et un chiffre.";
  return null;
}
