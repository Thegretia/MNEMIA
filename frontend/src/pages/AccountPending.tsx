import { Link, Navigate, useLocation } from "react-router-dom";
import { IconBack, IconClock } from "../components/Icon";
import { PublicLayout } from "../components/PublicLayout";
import { Steps, profileLabel } from "../components/Steps";

export default function AccountPending() {
  const st = useLocation().state as { email?: string; profile?: string } | null;
  if (!st?.email) return <Navigate to="/connexion" replace />;
  return (
    <PublicLayout>
      <section className="card">
        <div className="icon-tile icon-tile--accent"><IconClock size={26} /></div>
        <div className="eyebrow eyebrow--accent">Compte en attente</div>
        <h1 style={{ marginTop: 18 }}>Votre compte n'est pas encore validé</h1>
        <p className="card__lead">Vous pourrez vous connecter dès que l'administration aura validé votre inscription.</p>
        <Steps items={[
          { title: "Inscription envoyée", detail: `${profileLabel(st.profile)} · ${st.email}`, done: true },
          { title: "Adresse confirmée", detail: "Le lien reçu par e-mail a bien été utilisé.", done: true },
          { title: "Validation par l'administration", detail: "En attente. Un e-mail vous préviendra.", done: false },
        ]} />
        <Link to="/connexion" className="btn btn--outline"><IconBack size={19} /> Retour à la connexion</Link>
      </section>
    </PublicLayout>
  );
}
