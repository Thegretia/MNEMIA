import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout.jsx'
import Administration from './pages/Administration/Administration.jsx'
import Catalogue from './pages/Catalogue/Catalogue.jsx'
import Connexion from './pages/Connexion/Connexion.jsx'
import Encadrements from './pages/Encadrements/Encadrements.jsx'
import PageIntrouvable from './pages/Erreurs/PageIntrouvable.jsx'
import FicheMemoire from './pages/FicheMemoire/FicheMemoire.jsx'
import Import from './pages/Import/Import.jsx'
import Inscription from './pages/Inscription/Inscription.jsx'
import LecteurPdf from './pages/LecteurPdf/LecteurPdf.jsx'
import Profil from './pages/Profil/Profil.jsx'
import RechercheParPage from './pages/RechercheParPage/RechercheParPage.jsx'
import RevueFiche from './pages/RevueFiche/RevueFiche.jsx'
import MotDePasseOublie from './pages/MotDePasseOublie/MotDePasseOublie.jsx'
import ReinitialisationMotDePasse from './pages/ReinitialisationMotDePasse/ReinitialisationMotDePasse.jsx'

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Navigate to="/catalogue" replace />} />
        <Route path="connexion" element={<Connexion />} />
        <Route path="inscription" element={<Inscription />} />
        <Route path="forgot-password" element={<MotDePasseOublie />} />
        <Route path="reset-password" element={<ReinitialisationMotDePasse />} />
        <Route path="profil" element={<Profil />} />
        <Route path="catalogue" element={<Catalogue />} />
        <Route path="memoires/:id" element={<FicheMemoire />} />
        <Route path="memoires/:id/lecture" element={<LecteurPdf />} />
        <Route path="recherche-par-page" element={<RechercheParPage />} />
        <Route path="import" element={<Import />} />
        <Route path="revue/:id" element={<RevueFiche />} />
        <Route path="encadrements" element={<Encadrements />} />
        <Route path="administration" element={<Administration />} />
        <Route path="*" element={<PageIntrouvable />} />
      </Route>
    </Routes>
  )
}

