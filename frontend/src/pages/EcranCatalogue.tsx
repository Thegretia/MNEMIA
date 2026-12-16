import type { ComponentType } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { RequireAuth } from "../components/Guards";
import Catalogue from "./Catalogue/Catalogue.jsx";

type Fiche = { id: number };
// L'écran est en JavaScript : ses propriétés sont décrites ici pour TypeScript.
const Ecran = Catalogue as unknown as ComponentType<{
  onNavigate: (id: string) => void;
  onOuvrirFiche: (fiche: Fiche) => void;
  onOuvrirPdf: (fiche: Fiche) => void;
  onLogout: () => void;
}>;

/** Entrées du menu de l'écran dont l'identifiant diffère de l'adresse. */
const CHEMINS: Record<string, string> = {
  "recherche-page": "/recherche-par-page",
  "mes-encadrements": "/encadrements",
  listes: "/references",
};

function CatalogueRelie() {
  const navigate = useNavigate();
  const { logout } = useAuth();
  return (
    <Ecran
      onNavigate={(id) => navigate(CHEMINS[id] ?? `/${id}`)}
      onOuvrirFiche={(m) => navigate(`/memoires/${m.id}`)}
      onOuvrirPdf={(m) => navigate(`/memoires/${m.id}/lecture`)}
      onLogout={() => { logout(); navigate("/connexion", { replace: true }); }}
    />
  );
}

/** Relie l'écran de la tâche 6 au routeur, sans le modifier. Il a son propre menu : pas d'AppShell ici. */
export const EcranCatalogue = () => <RequireAuth><CatalogueRelie /></RequireAuth>;
