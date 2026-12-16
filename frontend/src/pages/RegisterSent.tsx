import { Link, Navigate, useLocation } from "react-router-dom";
import { IconBack, IconMail } from "../components/Icon";
import { PublicLayout } from "../components/PublicLayout";

/** État non dessiné dans les maquettes : confirmation d'envoi du lien après « Créer mon compte ». */
export default function RegisterSent() {
  const email = (useLocation().state as { email?: string } | null)?.email;
  if (!email) return <Navigate to="/inscription" replace />;
  return (
    <PublicLayout>
      <section className="card">
        <div className="icon-tile"><IconMail size={26} /></div>
        <h1 style={{ fontSize: 26 }}>Vérifiez votre boîte mail</h1>
        <p className="card__lead">Nous avons envoyé un lien de confirmation à <strong>{email}</strong>. Ouvrez-le pour confirmer votre adresse ; votre compte sera ensuite validé par l'administration.</p>
        <p className="hint" style={{ marginTop: 14 }}>Rien reçu ? Pensez à vérifier vos courriers indésirables.</p>
        <div style={{ marginTop: 22 }}><Link to="/connexion" className="btn btn--outline"><IconBack size={19} /> Retour à la connexion</Link></div>
      </section>
    </PublicLayout>
  );
}
