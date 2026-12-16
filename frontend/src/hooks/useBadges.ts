/** Compteurs affichés dans le menu. Branchés sur l'API aux tâches 14 (à vérifier) et 18 (comptes en attente). */
export function useBadges(): { toVerify: number; pendingAccounts: number } {
  return { toVerify: 0, pendingAccounts: 0 };
}
