import { Link } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { PublicLayout } from "../components/PublicLayout";

/** Écrans des autres tâches du cahier des charges : emplacement réservé, navigation fonctionnelle. */
const nonLivre = (task?: string) => (task ? `Cet écran correspond à la ${task} et n'est pas encore livré.` : "Cet écran n'est pas encore livré.");

export function ComingSoon({ title, task }: { title: string; task?: string }) {
  return (
    <AppShell title={title}>
      <div className="empty" style={{ marginTop: 20 }}>
        <h2>{title}</h2>
        <p>{nonLivre(task)}</p>
      </div>
    </AppShell>
  );
}

export function ComingSoonPublic({ title, task }: { title: string; task: string }) {
  return (
    <PublicLayout>
      <section className="card">
        <h1 style={{ fontSize: 26 }}>{title}</h1>
        <p className="card__lead">Cet écran correspond à la {task} et n'est pas encore livré.</p>
        <div style={{ marginTop: 22 }}><Link to="/connexion" className="btn btn--outline">Retour à la connexion</Link></div>
      </section>
    </PublicLayout>
  );
}

export function NotFound() {
  return (
    <PublicLayout>
      <section className="card">
        <h1 style={{ fontSize: 26 }}>Page introuvable</h1>
        <p className="card__lead">Cette page n'existe pas ou a été déplacée. Le mémoire est peut-être archivé.</p>
        <div style={{ marginTop: 22 }}><Link to="/catalogue" className="btn btn--outline">Aller au catalogue</Link></div>
      </section>
    </PublicLayout>
  );
}
