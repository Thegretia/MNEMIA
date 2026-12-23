import { useEffect, useState } from "react";
import { ArrowLeft, Download, ExternalLink, FileText, RefreshCw } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { isNotImplemented, memoiresApi } from "../api/memoires";
import { AppShell } from "../components/AppShell";
import { StatusAlert } from "../components/StatusAlert";
import styles from "./LecteurPdf.module.css";

type State =
  | { status: "loading" }
  | { status: "ready"; url: string }
  | { status: "unavailable"; message: string }
  | { status: "error"; message: string };

export default function LecteurPdf() {
  const { id = "" } = useParams();
  const [state, setState] = useState<State>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    const controleur = new AbortController();
    setState({ status: "loading" });
    memoiresApi.telechargerPdf(id, controleur.signal)
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setState({ status: "ready", url: objectUrl });
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (isNotImplemented(error)) {
          setState({ status: "unavailable", message: "Le lecteur PDF attend la route de consultation sécurisée du serveur." });
        } else {
          setState({ status: "error", message: error instanceof ApiError ? error.message : "Le document n'a pas pu être chargé." });
        }
      });
    return () => {
      active = false;
      controleur.abort(); // la requête en cours est annulée si on quitte la page ou change de mémoire
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id, attempt]);

  return (
    <AppShell title="Lecteur PDF">
      <div className={styles.page}>
        <Link to={`/memoires/${id}`} className={styles.retour}><ArrowLeft size={17} aria-hidden="true" /> Retour à la fiche</Link>
        <header className={styles.entete}>
          <div className={styles.titre}><span className={styles.icone}><FileText size={20} aria-hidden="true" /></span><div><p className={styles.surtitre}>Document d’archive</p><h2>Lecture du mémoire</h2><p>Les contrôles de lecture et de téléchargement dépendent des droits d’accès au document.</p></div></div>
          {state.status === "ready" && <div className={styles.actions}><a className="btn btn--outline" href={state.url} download={`memoire-${id}.pdf`}><Download size={17} aria-hidden="true" /> Télécharger</a><a className="btn btn--outline" href={state.url} target="_blank" rel="noreferrer"><ExternalLink size={17} aria-hidden="true" /> Nouvel onglet</a></div>}
        </header>

        {state.status === "loading" && <div className={styles.attente} role="status"><span className={styles.squelette} /><span>Chargement du PDF…</span></div>}
        {state.status === "unavailable" && <div className={styles.etat}><StatusAlert kind="warn">{state.message} Aucun document n’a été simulé.</StatusAlert></div>}
        {state.status === "error" && <div className={styles.etat}><StatusAlert kind="error">{state.message}</StatusAlert><button className="btn btn--outline" type="button" onClick={() => setAttempt((n) => n + 1)}><RefreshCw size={16} aria-hidden="true" /> Réessayer</button></div>}
        {state.status === "ready" && <iframe className={styles.lecteur} src={state.url} title={`Document PDF du mémoire ${id}`} />}
        {state.status === "ready" && (
          <p className={styles.mobile}>Sur téléphone, le navigateur n'affiche pas le PDF dans la page : utilisez « Nouvel onglet » ou « Télécharger » ci-dessus.</p>
        )}
      </div>
    </AppShell>
  );
}
