import type { Backup } from "../../api/backups";
import { formatBackupDate, formatSize, restoreBlockReason } from "../../utils/backups";
import { IconCheck, IconHistory, IconLoader, IconXCircle } from "../Icon";

const STATUS = {
  en_cours: { label: "En cours", cls: "pill--run", icon: <IconLoader size={14} className="spin" aria-hidden /> },
  terminee: { label: "Terminée", cls: "pill--ok", icon: <IconCheck size={14} aria-hidden /> },
  echouee: { label: "Échouée", cls: "pill--fail", icon: <IconXCircle size={14} aria-hidden /> },
} as const;

/** Une ligne de la liste « Sauvegardes disponibles ». L'état est donné par une icône ET un texte. */
export function BackupItem({ backup, restoreEnabled, onRestore }: { backup: Backup; restoreEnabled: boolean; onRestore: (b: Backup) => void }) {
  const s = STATUS[backup.status];
  const blocked = restoreBlockReason(backup);
  const contents = [backup.includes.database && "base de données", backup.includes.files && "fichiers"].filter(Boolean).join(" + ") || "contenu inconnu";
  const reasonId = `backup-${backup.id}-raison`;
  return (
    <li className="backup">
      <div className="backup__top">
        <h4 className="backup__date">{formatBackupDate(backup.created_at)}</h4>
        <span className={`pill ${s.cls}`}>{s.icon}{s.label}</span>
      </div>
      <p className="backup__meta">
        {contents} · {formatSize(backup.size_bytes)}
        {backup.files_count != null && <> · {backup.files_count} fichier{backup.files_count > 1 ? "s" : ""}</>}
        {backup.created_by && <> · par {backup.created_by}</>}
      </p>
      {backup.status === "terminee" && (
        <p className="backup__meta">
          {backup.integrity_ok === true ? "Intégrité vérifiée (SHA-256)" : backup.integrity_ok === false ? "Empreinte SHA-256 incorrecte" : "Intégrité pas encore vérifiée"}
        </p>
      )}
      {backup.error && <p className="backup__error">{backup.error}</p>}
      <div className="backup__actions">
        <button type="button" className="btn btn--outline btn--sm btn--fit backup__restore"
          disabled={!restoreEnabled || !!blocked} aria-describedby={blocked ? reasonId : undefined}
          onClick={() => onRestore(backup)}>
          <IconHistory size={16} aria-hidden /> Restaurer
        </button>
        {blocked && backup.status !== "en_cours" && <span id={reasonId} className="hint">{blocked}</span>}
      </div>
    </li>
  );
}
