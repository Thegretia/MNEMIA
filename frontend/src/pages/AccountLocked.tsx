import { Link, Navigate, useLocation } from "react-router-dom";
import { IconKey, IconLock, IconAlert } from "../components/Icon";
import { PublicLayout } from "../components/PublicLayout";

export default function AccountLocked() {
  const st = useLocation().state as { minutes?: number; max?: number } | null;
  if (!st?.minutes) return <Navigate to="/connexion" replace />;
  return (
    <PublicLayout>
      <section className="card">
        <div className="icon-tile icon-tile--danger"><IconLock size={26} /></div>
        <div className="eyebrow eyebrow--danger">Compte bloqué</div>
        <h1 style={{ marginTop: 18 }}>Compte temporairement bloqué</h1>
        <p className="card__lead">Après {st.max ?? 5} tentatives de connexion échouées, votre compte est bloqué pour protéger vos données.</p>
        <div className="alert alert--warn" style={{ margin: "22px 0" }} role="status">
          <IconAlert size={22} />
          <div>Vous pourrez réessayer dans <strong>{st.minutes} minute{st.minutes > 1 ? "s" : ""}</strong>, ou réinitialiser votre mot de passe dès maintenant.</div>
        </div>
        <div className="stack">
          <Link to="/mot-de-passe-oublie" className="btn btn--primary"><IconKey size={20} /> Réinitialiser le mot de passe</Link>
          <Link to="/connexion" className="btn btn--outline">Retour à la connexion</Link>
        </div>
      </section>
    </PublicLayout>
  );
}
