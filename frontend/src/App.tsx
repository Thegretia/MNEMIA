import { Suspense, lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth, RequireRole } from "./components/Guards";
import { EcranImport, EcranMemoires, VersModification } from "./pages/EcransGestion";
import AccountLocked from "./pages/AccountLocked";
import AccountPending from "./pages/AccountPending";
import { EcranOubli, EcranReinitialisation, VersOubli } from "./pages/EcransMotDePasse";
import ConfirmEmail from "./pages/ConfirmEmail";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import { NotFound } from "./pages/Placeholders";
import Register from "./pages/Register";
import RegisterSent from "./pages/RegisterSent";

const Journal = lazy(() => import("./pages/administration/Journal"));
const References = lazy(() => import("./pages/administration/References"));
const Backups = lazy(() => import("./pages/Backups"));
const Supervisions = lazy(() => import("./pages/Supervisions"));
const ModificationMemoire = lazy(() => import("./pages/ModificationMemoire/ModificationMemoire"));
const Catalogue = lazy(() => import("./pages/Catalogue/Catalogue"));
const LecteurPdf = lazy(() => import("./pages/LecteurPdf"));
const Statistiques = lazy(() => import("./pages/Statistiques"));
const ComptesRoles = lazy(() => import("./pages/ComptesRoles"));
const RevueFiche = lazy(() => import("./pages/RevueFiche/RevueFiche"));
const FicheMemoire = lazy(() => import("./pages/FicheMemoire/FicheMemoire"));
const AssistantIA = lazy(() => import("./pages/AssistantIA"));
const Profile = lazy(() => import("./pages/Profile"));

/** Écran d'attente pendant le chargement d'une page (chaque page est un morceau de code chargé à la demande). */
const Attente = () => <div role="status" style={{ padding: 40, textAlign: "center", color: "var(--muted)" }}>Chargement…</div>;

export default function App() {
  return (
    <Suspense fallback={<Attente />}>
    <Routes>
      {/* Page d'accueil publique ; un utilisateur connecté est envoyé au catalogue */}
      <Route path="/" element={<Landing />} />

      {/* Espace public : tâches 1 et 2 */}
      <Route path="/connexion" element={<Login />} />
      <Route path="/inscription" element={<Register />} />
      <Route path="/inscription/envoyee" element={<RegisterSent />} />
      <Route path="/confirmation" element={<ConfirmEmail />} />
      <Route path="/compte-en-attente" element={<AccountPending />} />
      <Route path="/compte-bloque" element={<AccountLocked />} />
      <Route path="/mot-de-passe-oublie" element={<VersOubli />} />
      <Route path="/forgot-password" element={<EcranOubli />} />
      <Route path="/reset-password" element={<EcranReinitialisation />} />
      {/* Adresses des liens envoyés par e-mail par le backend (backend/core/config.py) */}
      <Route path="/confirmer-email" element={<ConfirmEmail />} />
      <Route path="/reinitialiser-mot-de-passe" element={<EcranReinitialisation />} />

      {/* Autres tâches : emplacements réservés */}
      <Route path="/catalogue" element={<RequireAuth><Catalogue /></RequireAuth>} />
      <Route path="/assistant" element={<RequireAuth><AssistantIA /></RequireAuth>} />
      <Route path="/recherche-par-page" element={<RequireAuth><Navigate to="/catalogue?mode=page" replace /></RequireAuth>} />
      <Route path="/memoires" element={<EcranMemoires />} />
      <Route path="/memoires/:id/modifier" element={<VersModification />} />
      <Route path="/memoires/:id" element={<RequireAuth><FicheMemoire /></RequireAuth>} />
      {/* Tâche 16 : Modification d'un mémoire (personnel et administrateur ; le backend doit refaire ce contrôle) */}
      <Route path="/memoires/:id/modification" element={
        <RequireAuth>
          <RequireRole roles={["personnel"]} action="modifier un mémoire" reserved="au personnel administratif">
            <ModificationMemoire />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="/memoires/:id/lecture" element={<RequireAuth><LecteurPdf /></RequireAuth>} />
      <Route path="/import" element={<EcranImport />} />
      {/* Tâche 15 : Revue de fiche ; /revue/nouveau pour une saisie manuelle complète */}
      <Route path="/revue/:id" element={
        <RequireAuth>
          <RequireRole roles={["personnel"]} action="vérifier une fiche" reserved="au personnel administratif">
            <RevueFiche />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="/administration" element={<RequireAuth><RequireRole roles={["admin"]} action="accéder à l'administration" reserved="à l'administrateur"><Navigate to="/references" replace /></RequireRole></RequireAuth>} />
      {/* Tâche 11 : Mon profil (tout utilisateur connecté) */}
      <Route path="/profil" element={<RequireAuth><Profile /></RequireAuth>} />
      {/* Tâche 12 : Mes encadrements (rôle Enseignant ; le backend doit refaire ce contrôle) */}
      <Route path="/encadrements" element={
        <RequireAuth>
          <RequireRole roles={["enseignant"]} strict action="consulter les encadrements" reserved="aux enseignants">
            <Supervisions />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="/statistiques" element={
        <RequireAuth>
          <RequireRole roles={["personnel", "admin"]} action="consulter les statistiques" reserved="au personnel administratif et à l'administrateur">
            <Statistiques />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="/comptes" element={
        <RequireAuth>
          <RequireRole roles={["admin"]} action="gérer les comptes et les rôles" reserved="à l'administrateur">
            <ComptesRoles />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="/references" element={<References />} />
      <Route path="/journal" element={<Journal />} />
      {/* Tâche 21 : Sauvegardes et restauration (administrateur seulement ; le backend doit refaire ce contrôle) */}
      <Route path="/sauvegardes" element={
        <RequireAuth>
          <RequireRole roles={["admin"]} action="gérer les sauvegardes" reserved="à l'administrateur">
            <Backups />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="*" element={<NotFound />} />
    </Routes>
    </Suspense>
  );
}
