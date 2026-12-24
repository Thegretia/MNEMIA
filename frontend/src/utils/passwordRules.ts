/**
 * Règle de mot de passe du backend (backend/domain/password_policy.py) : 10 à 128 caractères,
 * au moins une lettre et un chiffre, pas d'espace au début ni à la fin, et ne pas reprendre l'e-mail.
 * Fichier unique pour tous les écrans (inscription, profil, réinitialisation) ; le serveur reste l'autorité.
 */
export const PASSWORD_MIN = 10;
export const PASSWORD_MAX = 128;

export const PASSWORD_RULES = [
  { id: "len", label: `Au moins ${PASSWORD_MIN} caractères`, test: (p: string) => p.length >= PASSWORD_MIN && p.length <= PASSWORD_MAX },
  { id: "letter", label: "Au moins une lettre", test: (p: string) => /\p{L}/u.test(p) },
  { id: "digit", label: "Au moins un chiffre", test: (p: string) => /\d/.test(p) },
  { id: "trim", label: "Pas d'espace au début ni à la fin", test: (p: string) => p.length > 0 && p.trim() === p },
];

export const checkPassword = (p: string) => PASSWORD_RULES.map((r) => ({ ...r, ok: r.test(p) }));
export const isPasswordValid = (p: string) => checkPassword(p).every((r) => r.ok);
export const isEmailValid = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim());

/** Premier problème rencontré (message prêt à afficher), ou null si le mot de passe convient. */
export function passwordProblem(p: string, email?: string): string | null {
  if (p.length < PASSWORD_MIN) return `Au moins ${PASSWORD_MIN} caractères.`;
  if (p.length > PASSWORD_MAX) return `${PASSWORD_MAX} caractères au maximum.`;
  if (!/\p{L}/u.test(p) || !/\d/.test(p)) return "Utilisez au moins une lettre et un chiffre.";
  if (p.trim() !== p) return "Pas d'espace au début ni à la fin.";
  if (email) {
    const e = email.trim().toLowerCase();
    if (p.toLowerCase() === e || p.toLowerCase() === e.split("@")[0]) return "Ne reprenez pas votre adresse électronique.";
  }
  return null;
}
