import type { Backup } from "../api/backups";

const dateFmt = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });

export function formatBackupDate(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : dateFmt.format(d);
}

/** Taille lisible en français : 1,5 Go, 320 Mo, 12 Ko. */
export function formatSize(bytes: number | null): string {
  if (bytes == null || bytes < 0) return "Taille inconnue";
  const units = ["octets", "Ko", "Mo", "Go", "To"];
  let v = bytes;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  const n = i === 0 ? String(v) : v.toLocaleString("fr-FR", { maximumFractionDigits: 1 });
  return `${n} ${units[i]}`;
}

/** Une sauvegarde ne peut être restaurée que si elle est terminée, complète et intègre. */
export function restoreBlockReason(b: Backup): string | null {
  if (b.status === "en_cours") return "Sauvegarde en cours.";
  if (b.status === "echouee") return "Sauvegarde échouée.";
  if (!b.includes.database || !b.includes.files) return "Sauvegarde incomplète (base ou fichiers manquants).";
  if (b.integrity_ok === false) return "Intégrité non vérifiée : empreinte incorrecte.";
  if (b.integrity_ok == null) return "Intégrité pas encore vérifiée.";
  return null;
}

export const canRestore = (b: Backup) => restoreBlockReason(b) === null;

/** Plus récente d'abord. */
export const sortBackups = (items: Backup[]) =>
  [...items].sort((a, b) => b.created_at.localeCompare(a.created_at));

export const hasRunningBackup = (items: Backup[]) => items.some((b) => b.status === "en_cours");
