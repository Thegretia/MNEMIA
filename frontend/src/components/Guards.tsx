import type { ReactNode } from "react";
import { Navigate, useLocation, Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import type { Role } from "../api/auth";
import { AppShell } from "./AppShell";
import { IconLock } from "./Icon";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <div style={{ padding: 40, textAlign: "center", color: "var(--muted)" }}>Chargement…</div>;
  if (!user) return <Navigate to="/connexion" replace state={{ from: loc.pathname + loc.search }} />;
  return <>{children}</>;
}

const roleLabel = (roles: Role[]) =>
  roles.includes("admin") ? "Administrateur" : roles.includes("personnel") ? "Personnel" : roles.includes("enseignant") ? "Enseignant(e)" : "Étudiant(e)";

/** Page 403 : « Accès refusé » (maquette des pages d'état). */
export function Forbidden({ action, reserved }: { action: string; reserved: string }) {
  const { user } = useAuth();
  return (
    <AppShell title="Accès refusé">
      <div className="state">
        <div className="state__tile"><IconLock size={38} /></div>
        <div className="state__code">ERREUR 403</div>
        <h1>Accès refusé</h1>
        <p>Votre compte ({roleLabel(user?.roles ?? [])}) n'a pas les droits pour {action}. Cette action est réservée {reserved}.</p>
        <div className="state__actions">
          <Link to="/catalogue" className="btn btn--primary">Retour au catalogue</Link>
          <Link to="/profil" className="btn btn--outline">Voir mon profil</Link>
        </div>
        <p style={{ fontSize: 15 }}>Vous pensez que c'est une erreur ? Contactez l'administration du département.</p>
      </div>
    </AppShell>
  );
}

/** `strict` : l'administrateur n'entre pas d'office (écran propre à un rôle, comme « Mes encadrements »). */
export function RequireRole({ roles, action, reserved, strict = false, children }: { roles: Role[]; action: string; reserved: string; strict?: boolean; children: ReactNode }) {
  const { hasRole, user } = useAuth();
  const autorise = strict ? !!user && roles.some((r) => user.roles.includes(r)) : hasRole(...roles);
  if (!autorise) return <Forbidden action={action} reserved={reserved} />;
  return <>{children}</>;
}
