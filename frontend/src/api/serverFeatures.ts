import { ApiError, demoMode } from "./client";

/**
 * Disponibilité des fonctions côté serveur (interfaces 11 et 12).
 *
 * Une fonction marquée `false` n'a PAS de route implémentée dans le backend :
 * le service correspondant n'envoie aucune requête et renvoie une erreur
 * `not_implemented`, affichée telle quelle à l'utilisateur. Aucun faux succès.
 *
 * Pour activer une fonction quand le backend l'aura livrée (contrat validé) :
 * - passer la valeur à `true` ci-dessous, ou
 * - lancer Vite avec VITE_API_ACTIVE="profileUpdate,passwordChange,supervisions".
 *
 * Contrats proposés : docs/contrats-api-interfaces-11-12.md
 */
export const serverFeatures = {
  /** GET /api/auth/me : existe (branche feature/connexion). */
  profileRead: true,
  /** PATCH /api/users/me : route indicative du dossier de conception, non implémentée. */
  profileUpdate: false,
  /** Changement de mot de passe en session : aucune route définie, contrat proposé. */
  passwordChange: false,
  /** GET /api/enseignants/me/encadrements : route indicative, non implémentée. */
  supervisions: false,
} as const;

export type ServerFeature = keyof typeof serverFeatures;

function activeFromEnv(): string[] {
  const raw = (import.meta.env.VITE_API_ACTIVE as string | undefined) ?? "";
  return raw.split(",").map((s) => s.trim()).filter(Boolean);
}

export function isServerFeatureAvailable(feature: ServerFeature): boolean {
  if (demoMode) return true;
  return serverFeatures[feature] || activeFromEnv().includes(feature);
}

export const NOT_IMPLEMENTED = "not_implemented";

export function notImplementedError(): ApiError {
  return new ApiError(501, {
    code: NOT_IMPLEMENTED,
    message: "Cette fonction n'est pas encore disponible côté serveur. Aucune modification n'a été enregistrée.",
  });
}

export function isNotImplemented(err: unknown): boolean {
  return err instanceof ApiError && err.code === NOT_IMPLEMENTED;
}

/**
 * Exécute l'appel seulement si la fonction est disponible.
 * Si la route répond 404/405 (route encore absente), l'erreur est traduite
 * en `not_implemented` plutôt qu'en message technique.
 */
export async function callServerFeature<T>(feature: ServerFeature, call: () => Promise<T>): Promise<T> {
  if (!isServerFeatureAvailable(feature)) throw notImplementedError();
  try {
    return await call();
  } catch (err) {
    // 404 générique de FastAPI (« Not Found » → code http_error) ou 405 : la route n'existe pas encore.
    if (err instanceof ApiError && (err.status === 405 || (err.status === 404 && ["http_error", "server_error"].includes(err.code)))) {
      throw notImplementedError();
    }
    throw err;
  }
}
