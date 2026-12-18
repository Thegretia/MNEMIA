import type { ComponentType } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import type { SessionUser } from "../api/v1";
import { useAuth } from "../auth/AuthContext";
import { useBadges } from "../hooks/useBadges";
import { Sidebar } from "../pages/navigation/naviagation.jsx";

/**
 * Relie le menu latéral de Sandra (pages/navigation/naviagation.jsx, maquette 05) au compte connecté
 * et au routeur, sans modifier son composant. AppShell l'affiche fixe sur grand écran, en tiroir sur mobile.
 */
type UtilisateurMenu = { nom: string; prenom: string; roles: string[] };
// Le menu est en JavaScript : ses propriétés sont décrites ici pour TypeScript.
const Menu = Sidebar as unknown as ComponentType<{
  utilisateur?: UtilisateurMenu;
  compteurs: { memoires_a_verifier: number; inscriptions_en_attente: number };
  actif?: string;
  onNavigate: (id: string) => void;
  onLogout: () => void;
  onProfil: () => void;
  ouvert?: boolean;
  onFermer?: () => void;
}>;

/** Identifiant d'entrée du menu → adresse de l'écran. */
const CHEMINS: Record<string, string> = {
  catalogue: "/catalogue",
  "recherche-page": "/recherche-par-page",
  "mes-encadrements": "/encadrements",
  import: "/import",
  memoires: "/memoires",
  statistiques: "/statistiques",
  comptes: "/comptes",
  listes: "/references",
  journal: "/journal",
  sauvegardes: "/sauvegardes",
};

/** Entrée à surligner : la revue d'une fiche fait partie de « Mémoires ». */
function entreeActive(chemin: string): string | undefined {
  if (chemin.startsWith("/revue")) return "memoires";
  return Object.keys(CHEMINS).find((id) => chemin === CHEMINS[id] || chemin.startsWith(`${CHEMINS[id]}/`));
}

/** Le menu attend nom et prénom séparés : le dernier mot du nom complet sert de prénom (« Ngo Bassa Line » → NL). */
function versUtilisateurMenu(user: SessionUser | null): UtilisateurMenu | undefined {
  if (!user) return undefined;
  const mots = user.full_name.trim().split(/\s+/);
  const prenom = mots.length > 1 ? mots.pop() ?? "" : "";
  return { nom: mots.join(" "), prenom, roles: user.roles.map((r) => (r === "admin" ? "administrateur" : r)) };
}

/** `ouvert` / `onFermer` : mode tiroir (mobile), prévu par le composant de Sandra. */
export function MenuLateral({ ouvert, onFermer }: { ouvert?: boolean; onFermer?: () => void } = {}) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const badges = useBadges();
  return (
    <Menu
      utilisateur={versUtilisateurMenu(user)}
      compteurs={{ memoires_a_verifier: badges.toVerify, inscriptions_en_attente: badges.pendingAccounts }}
      actif={entreeActive(pathname)}
      onNavigate={(id) => navigate(CHEMINS[id] ?? "/catalogue")}
      onProfil={() => navigate("/profil")}
      onLogout={async () => { if (await logout()) navigate("/connexion", { replace: true }); }}
      ouvert={ouvert}
      onFermer={onFermer}
    />
  );
}
