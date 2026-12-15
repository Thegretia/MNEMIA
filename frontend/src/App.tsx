import { Navigate, Route, Routes } from "react-router-dom";
import { RequireAuth, RequireRole } from "./components/Guards";
import AccountLocked from "./pages/AccountLocked";
import AccountPending from "./pages/AccountPending";
import ConfirmEmail from "./pages/ConfirmEmail";
import Login from "./pages/Login";
import { ComingSoon, ComingSoonPublic, NotFound } from "./pages/Placeholders";
import Register from "./pages/Register";
import RegisterSent from "./pages/RegisterSent";
import Supervisions from "./pages/Supervisions";

const guarded = (title: string, task?: string) => (
  <RequireAuth><ComingSoon title={title} task={task} /></RequireAuth>
);

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/catalogue" replace />} />

      {/* Espace public : tâches 1 et 2 */}
      <Route path="/connexion" element={<Login />} />
      <Route path="/inscription" element={<Register />} />
      <Route path="/inscription/envoyee" element={<RegisterSent />} />
      <Route path="/confirmation" element={<ConfirmEmail />} />
      <Route path="/compte-en-attente" element={<AccountPending />} />
      <Route path="/compte-bloque" element={<AccountLocked />} />
      <Route path="/mot-de-passe-oublie" element={<ComingSoonPublic title="Mot de passe oublié" task="tâche 4" />} />

      {/* Autres tâches : emplacements réservés */}
      <Route path="/catalogue" element={guarded("Catalogue", "tâche 6")} />
      <Route path="/recherche-par-page" element={guarded("Recherche par page", "tâche 7")} />
      <Route path="/memoires" element={guarded("Mémoires", "tâche 14")} />
      <Route path="/memoires/:id" element={guarded("Fiche mémoire", "tâche 8")} />
      <Route path="/memoires/:id/modification" element={guarded("Modification du mémoire", "tâche 16")} />
      <Route path="/memoires/:id/lecture" element={guarded("Lecteur PDF", "tâche 9")} />
      <Route path="/import" element={guarded("Import", "tâche 13")} />
      <Route path="/revue/:id" element={guarded("Revue de la fiche", "tâche 15")} />
      <Route path="/administration" element={guarded("Administration")} />
      <Route path="/profil" element={guarded("Mon profil", "tâche 11")} />
      {/* Tâche 12 : Mes encadrements (rôle Enseignant ; le backend doit refaire ce contrôle) */}
      <Route path="/encadrements" element={
        <RequireAuth>
          <RequireRole roles={["enseignant"]} action="consulter les encadrements" reserved="aux enseignants">
            <Supervisions />
          </RequireRole>
        </RequireAuth>
      } />
      <Route path="/statistiques" element={guarded("Statistiques", "tâche 17")} />
      <Route path="/comptes" element={guarded("Comptes et rôles", "tâche 18")} />
      <Route path="/references" element={guarded("Listes de référence", "tâche 19")} />
      <Route path="/journal" element={guarded("Journal", "tâche 20")} />
      <Route path="/sauvegardes" element={guarded("Sauvegardes", "tâche 21")} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
