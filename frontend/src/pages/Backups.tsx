import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import { backupsApi, isBackupsServerReady, isNotImplemented, type Backup } from "../api/backups";
import { AppShell } from "../components/AppShell";
import { BackupItem } from "../components/backups/BackupItem";
import { RestoreDialog } from "../components/backups/RestoreDialog";
import { IconDb, IconLoader, IconRefresh } from "../components/Icon";
import { StatusAlert, type AlertKind } from "../components/StatusAlert";
import { hasRunningBackup, sortBackups } from "../utils/backups";
import "../styles/backups.css";

type ListState =
  | { status: "unavailable" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; items: Backup[] };

type Feedback = { kind: AlertKind; text: string } | null;

/** Intervalle de rafraîchissement pendant qu'une sauvegarde est « en cours ». */
export const POLL_MS = 5000;

const messageOf = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback);

async function fetchList(): Promise<ListState> {
  try {
    return { status: "ready", items: sortBackups(await backupsApi.list()) };
  } catch (err) {
    if (isNotImplemented(err)) return { status: "unavailable" };
    return { status: "error", message: messageOf(err, "Impossible de charger les sauvegardes.") };
  }
}

/**
 * Interface 21 « Sauvegardes et restauration » (administrateur).
 * Toutes les données viennent du serveur. Si les routes n'existent pas encore, la page le dit
 * clairement et n'envoie aucune requête : jamais de faux succès.
 */
export default function Backups() {
  const serverReady = isBackupsServerReady();
  const [list, setList] = useState<ListState>(serverReady ? { status: "loading" } : { status: "unavailable" });
  const [attempt, setAttempt] = useState(0);
  const [launching, setLaunching] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);
  const [target, setTarget] = useState<Backup | null>(null);
  const [restoring, setRestoring] = useState(false);
  const [restoreError, setRestoreError] = useState<string | null>(null);

  /** Recharge la liste depuis le serveur (après une action ou sur « Actualiser »). */
  const load = useCallback(async () => setList(await fetchList()), []);

  useEffect(() => {
    if (!serverReady) return;
    let alive = true;
    fetchList().then((s) => alive && setList(s));
    return () => { alive = false; };
  }, [serverReady, attempt]);

  // Rafraîchit la liste tant qu'une sauvegarde est en cours.
  const running = list.status === "ready" && hasRunningBackup(list.items);
  useEffect(() => {
    if (!running) return;
    let alive = true;
    const t = setTimeout(() => fetchList().then((s) => alive && setList(s)), POLL_MS);
    return () => { alive = false; clearTimeout(t); };
  }, [running, list]);

  const retry = () => { setList({ status: "loading" }); setAttempt((n) => n + 1); };

  async function launch() {
    if (launching || !serverReady) return;
    setLaunching(true);
    setFeedback(null);
    try {
      await backupsApi.create();
      setFeedback({ kind: "ok", text: "Sauvegarde lancée. Elle apparaît dans la liste avec l'état « En cours »." });
      await load();
    } catch (err) {
      setFeedback({ kind: isNotImplemented(err) ? "warn" : "error", text: messageOf(err, "La sauvegarde n'a pas pu être lancée.") });
    } finally {
      setLaunching(false);
    }
  }

  async function confirmRestore(confirmation: string) {
    if (!target || restoring) return;
    setRestoring(true);
    setRestoreError(null);
    try {
      const res = await backupsApi.restore(target.id, confirmation);
      setTarget(null);
      setFeedback({
        kind: "ok",
        text: res.message || (res.status === "terminee" ? "Restauration terminée." : "Restauration lancée. La plateforme peut être indisponible quelques minutes."),
      });
      await load();
    } catch (err) {
      setRestoreError(messageOf(err, "La restauration n'a pas pu être lancée. Aucune donnée n'a été modifiée."));
    } finally {
      setRestoring(false);
    }
  }

  const closeDialog = () => { if (!restoring) { setTarget(null); setRestoreError(null); } };
  const actionsEnabled = serverReady && list.status !== "unavailable";

  return (
    <AppShell title="Sauvegardes">
      <div className="backups-page">
      <p className="page-eyebrow">Administration</p>
      <h2 className="page-title">Sauvegardes et restauration</h2>
      <p className="page-lead">Sauvegardez la base de données et les fichiers, ou restaurez une sauvegarde précédente.</p>

      <div className="backups-stack">
        {!actionsEnabled && (
          <StatusAlert kind="warn" id="sauvegardes-indispo">
            Les sauvegardes ne sont pas encore disponibles côté serveur. Aucune sauvegarde ne peut être lancée ni restaurée pour le moment.
          </StatusAlert>
        )}

        <section className="card backups-card" aria-labelledby="sauvegarde-titre">
          <div className="backups-card__head">
            <span className="icon-tile backups-tile" aria-hidden><IconDb size={24} /></span>
            <div>
              <h3 id="sauvegarde-titre" className="backups-sec">Nouvelle sauvegarde</h3>
              <p className="card__lead backups-lead">Copie complète de la base de données et des fichiers PDF stockés. L'opération se fait en arrière-plan.</p>
            </div>
          </div>
          {feedback && <StatusAlert kind={feedback.kind}>{feedback.text}</StatusAlert>}
          <div className="backups-actions">
            <button type="button" className="btn btn--primary btn--fit backups-btn" onClick={launch}
              disabled={!actionsEnabled || launching || running}
              aria-describedby={!actionsEnabled ? "sauvegardes-indispo" : undefined}>
              {launching ? <IconLoader size={18} className="spin" aria-hidden /> : <IconDb size={18} aria-hidden />} Lancer une sauvegarde
            </button>
          </div>
          {running && <p className="hint">Une sauvegarde est déjà en cours. Attendez qu'elle se termine.</p>}
        </section>

        <section className="card backups-card" aria-labelledby="liste-titre" aria-busy={list.status === "loading"}>
          <div className="backups-list-head">
            <h3 id="liste-titre" className="backups-sec">Sauvegardes disponibles</h3>
            {list.status === "ready" && (
              <button type="button" className="btn btn--outline btn--sm btn--fit" onClick={() => void load()}>
                <IconRefresh size={16} aria-hidden /> Actualiser
              </button>
            )}
          </div>
          <p className="hint">La restauration remplace les données actuelles. Une confirmation vous sera demandée.</p>

          {list.status === "unavailable" && (
            <div className="empty backups-empty">La liste des sauvegardes s'affichera ici dès que le serveur proposera cette fonction.</div>
          )}
          {list.status === "loading" && (
            <>
              <span className="sr-only" role="status">Chargement des sauvegardes…</span>
              <div className="skeleton backups-skeleton" />
            </>
          )}
          {list.status === "error" && (
            <div className="stack">
              <StatusAlert kind="error">{list.message}</StatusAlert>
              <button type="button" className="btn btn--outline btn--fit" onClick={retry}>
                <IconRefresh size={18} aria-hidden /> Réessayer
              </button>
            </div>
          )}
          {list.status === "ready" && list.items.length === 0 && (
            <div className="empty backups-empty">Aucune sauvegarde pour le moment. Lancez la première ci-dessus.</div>
          )}
          {list.status === "ready" && list.items.length > 0 && (
            <ul className="backups-list">
              {list.items.map((b) => (
                <BackupItem key={b.id} backup={b} restoreEnabled={!restoring}
                  onRestore={(x) => { setRestoreError(null); setTarget(x); }} />
              ))}
            </ul>
          )}
        </section>
      </div>

      {target && (
        <RestoreDialog backup={target} busy={restoring} error={restoreError} onCancel={closeDialog} onConfirm={confirmRestore} />
      )}
      </div>
    </AppShell>
  );
}
