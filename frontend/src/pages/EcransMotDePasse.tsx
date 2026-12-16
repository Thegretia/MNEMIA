import { Navigate } from "react-router-dom";
import MotDePasseOublie from "./MotDePasseOublie/MotDePasseOublie.jsx";
import ReinitialisationMotDePasse from "./ReinitialisationMotDePasse/ReinitialisationMotDePasse.jsx";
import "../styles/auth-compat.css";

/** Branche les écrans de la tâche 4 sans les modifier ; le conteneur limite la portée de styles/auth.css. */
export const EcranOubli = () => <div className="ecran-mot-de-passe"><MotDePasseOublie /></div>;
export const EcranReinitialisation = () => <div className="ecran-mot-de-passe"><ReinitialisationMotDePasse /></div>;
/** /mot-de-passe-oublie est le lien de la page de connexion. */
export const VersOubli = () => <Navigate to="/forgot-password" replace />;
