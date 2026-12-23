import { useEffect, useState } from "react";
import { statsApi } from "../api/stats";
import { useAuth } from "../auth/AuthContext";

/**
 * Compteurs affichés dans le menu : fiches à vérifier et comptes en attente (GET /v1/stats/overview).
 * Réservé au personnel et à l'administrateur ; pour les autres rôles, ou si le serveur ne répond pas, tout reste à 0.
 */
export function useBadges(): { toVerify: number; pendingAccounts: number } {
  const { user } = useAuth();
  const [compteurs, setCompteurs] = useState({ toVerify: 0, pendingAccounts: 0 });
  const autorise = !!user && (user.roles.includes("admin") || user.roles.includes("personnel"));
  const admin = !!user && user.roles.includes("admin");

  useEffect(() => {
    if (!autorise) return;
    let actif = true;
    statsApi.apercu()
      .then((s) => { if (actif) setCompteurs({ toVerify: s.aVerifier, pendingAccounts: admin ? s.comptesEnAttente : 0 }); })
      .catch(() => { /* compteurs facultatifs : l'écran reste utilisable sans eux */ });
    return () => { actif = false; };
  }, [autorise, admin, user?.full_name]);

  return autorise ? compteurs : { toVerify: 0, pendingAccounts: 0 };
}
