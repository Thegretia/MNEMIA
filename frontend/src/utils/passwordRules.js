// À ALIGNER avec les règles du backend (le serveur reste l'autorité).
export const PASSWORD_RULES = [
  { id: "len", label: "Au moins 8 caractères", test: (p) => p.length >= 8 },
  { id: "upper", label: "Une majuscule", test: (p) => /[A-Z]/.test(p) },
  { id: "lower", label: "Une minuscule", test: (p) => /[a-z]/.test(p) },
  { id: "digit", label: "Un chiffre", test: (p) => /\d/.test(p) },
];
export const checkPassword = (p) => PASSWORD_RULES.map((r) => ({ ...r, ok: r.test(p) }));
export const isPasswordValid = (p) => checkPassword(p).every((r) => r.ok);
export const isEmailValid = (e) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim());
