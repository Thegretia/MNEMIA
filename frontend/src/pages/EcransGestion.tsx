import { Navigate, useParams } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { RequireAuth, RequireRole } from "../components/Guards";
import GestionMemoires from "./GestionMemoires/GestionMemoires";
import Import from "./Import/Import";
import "../styles/gestion.css";
import "../styles/gestion-compat.css";

/**
 * Place les écrans des tâches 13 et 14 dans le cadre commun (menu, contrôle du rôle), sans les modifier.
 * Réservés au personnel et à l'administrateur ; le backend doit refaire ce contrôle.
 */
export const EcranImport = () => (
  <RequireAuth>
    <RequireRole roles={["personnel", "admin"]} action="importer des mémoires" reserved="au personnel administratif et à l'administrateur">
      <AppShell title="Import"><div className="ecran-gestion"><Import /></div></AppShell>
    </RequireRole>
  </RequireAuth>
);

export const EcranMemoires = () => (
  <RequireAuth>
    <RequireRole roles={["personnel", "admin"]} action="gérer les mémoires" reserved="au personnel administratif et à l'administrateur">
      <AppShell title="Mémoires"><div className="ecran-gestion"><GestionMemoires /></div></AppShell>
    </RequireRole>
  </RequireAuth>
);

/** Le bouton « Modifier » de la liste pointe vers /modifier ; la tâche 16 est servie sous /modification. */
export const VersModification = () => <Navigate to={`/memoires/${useParams().id}/modification`} replace />;
