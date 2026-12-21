import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { RESTORE_CONFIRMATION_WORD, type Backup } from "../../api/backups";
import { formatBackupDate } from "../../utils/backups";
import { IconAlert, IconHistory, IconLoader, IconX } from "../Icon";
import { StatusAlert } from "../StatusAlert";

type Props = {
  backup: Backup;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onConfirm: (confirmation: string) => void;
};

/**
 * Fenêtre de confirmation OBLIGATOIRE avant toute restauration.
 * Deux gestes distincts : cocher la case ET recopier le mot RESTAURER.
 * Le bouton reste désactivé tant que les deux ne sont pas faits. Le serveur doit refaire le contrôle.
 */
export function RestoreDialog({ backup, busy, error, onCancel, onConfirm }: Props) {
  const titleId = useId();
  const descId = useId();
  const [understood, setUnderstood] = useState(false);
  const [word, setWord] = useState("");
  const firstRef = useRef<HTMLInputElement>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const ready = understood && word.trim() === RESTORE_CONFIRMATION_WORD;

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    firstRef.current?.focus();
    return () => previous?.focus?.();
  }, []);

  function onKeyDown(e: KeyboardEvent) {
    if (e.key === "Escape" && !busy) { e.stopPropagation(); onCancel(); return; }
    if (e.key !== "Tab" || !boxRef.current) return;
    // Garde le focus dans la fenêtre.
    const items = boxRef.current.querySelectorAll<HTMLElement>("button:not([disabled]), input:not([disabled])");
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (ready && !busy) onConfirm(word.trim());
  }

  return (
    <div className="restore-back" onKeyDown={onKeyDown}>
      <div ref={boxRef} className="restore-dialog" role="alertdialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={descId}>
        <div className="restore-dialog__head">
          <h3 id={titleId}>Restaurer cette sauvegarde&nbsp;?</h3>
          <button type="button" className="restore-dialog__close" onClick={onCancel} disabled={busy} aria-label="Fermer sans restaurer">
            <IconX size={20} aria-hidden />
          </button>
        </div>
        <p className="restore-dialog__date">Sauvegarde du {formatBackupDate(backup.created_at)}</p>

        <div id={descId} className="alert alert--error restore-dialog__warn">
          <IconAlert size={20} aria-hidden />
          <div>
            <strong>Action irréversible.</strong> La base de données et les fichiers actuels seront remplacés par ceux de cette sauvegarde.
            Tout ce qui a été ajouté ou modifié après cette date sera perdu. Pendant la restauration, la plateforme peut être indisponible.
          </div>
        </div>

        <form className="form restore-dialog__form" onSubmit={submit} noValidate>
          <label className="restore-dialog__check">
            <input ref={firstRef} type="checkbox" checked={understood} disabled={busy}
              onChange={(e) => setUnderstood(e.target.checked)} />
            <span>J'ai compris que les données actuelles seront remplacées.</span>
          </label>
          <div className="field">
            <label className="label" htmlFor={`${titleId}-mot`}>
              Pour confirmer, tapez <strong>{RESTORE_CONFIRMATION_WORD}</strong>
            </label>
            <input id={`${titleId}-mot`} className="input" value={word} disabled={busy} autoComplete="off" spellCheck={false}
              autoCapitalize="characters" onChange={(e) => setWord(e.target.value)} />
          </div>
          {error && <StatusAlert kind="error">{error}</StatusAlert>}
          <div className="restore-dialog__actions">
            <button type="button" className="btn btn--outline btn--fit" onClick={onCancel} disabled={busy}>Annuler</button>
            <button type="submit" className="btn btn--danger btn--fit" disabled={!ready || busy}>
              {busy ? <IconLoader size={18} className="spin" aria-hidden /> : <IconHistory size={18} aria-hidden />} Confirmer la restauration
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
