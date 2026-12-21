import { api, ApiError, demoMode } from "./client";

/**
 * Service de l'interface 21 « Sauvegardes et restauration » (administrateur seulement).
 *
 * Routes du dossier de conception (§10.2) : POST /api/admin/backups et POST /api/admin/restore.
 * Route PROPOSÉE en plus (nécessaire pour choisir la sauvegarde à restaurer) : GET /api/admin/backups.
 * Aucune de ces routes n'existe encore côté backend : le service est donc DÉSACTIVÉ par défaut.
 * Il n'envoie aucune requête et renvoie l'erreur `not_implemented`, affichée telle quelle. Aucun faux succès.
 *
 * Pour l'activer quand le backend aura livré les routes (contrat validé) :
 * - passer BACKUPS_SERVER_READY à `true`, ou
 * - lancer Vite avec VITE_API_ACTIVE="backups".
 *
 * Contrat : docs/contrat-api-interface-21-sauvegardes.md
 */
export const BACKUPS_SERVER_READY = false;

export type BackupStatus = "en_cours" | "terminee" | "echouee";

export type Backup = {
  id: string;
  created_at: string; // ISO 8601
  status: BackupStatus;
  /** Contenu réellement sauvegardé. Une sauvegarde complète contient les deux. */
  includes: { database: boolean; files: boolean };
  size_bytes: number | null;
  files_count: number | null;
  /** Empreinte SHA-256 vérifiée par le serveur : true = intègre, false = corrompue, null = pas encore vérifiée. */
  integrity_ok: boolean | null;
  created_by: string | null;
  error: string | null;
};

export type RestoreResult = { status: "en_cours" | "terminee"; message: string };

/** Mot que l'administrateur doit recopier. Le serveur DOIT refaire ce contrôle. */
export const RESTORE_CONFIRMATION_WORD = "RESTAURER";

export const BACKUP_ENDPOINTS = {
  list: "/admin/backups",
  create: "/admin/backups",
  restore: "/admin/restore",
} as const;

export const NOT_IMPLEMENTED = "not_implemented";

export function isBackupsServerReady(): boolean {
  if (demoMode) return true;
  const raw = (import.meta.env.VITE_API_ACTIVE as string | undefined) ?? "";
  return BACKUPS_SERVER_READY || raw.split(",").map((s) => s.trim()).includes("backups");
}

function notImplemented(): ApiError {
  return new ApiError(501, {
    code: NOT_IMPLEMENTED,
    message: "Les sauvegardes ne sont pas encore disponibles côté serveur. Aucune action n'a été lancée.",
  });
}

export function isNotImplemented(err: unknown): boolean {
  return err instanceof ApiError && err.code === NOT_IMPLEMENTED;
}

async function guarded<T>(call: () => Promise<T>): Promise<T> {
  if (!isBackupsServerReady()) throw notImplemented();
  try {
    return await call();
  } catch (err) {
    // 404 générique (route absente) ou 405 : on n'affiche pas un message technique.
    if (err instanceof ApiError && (err.status === 405 || (err.status === 404 && ["http_error", "server_error"].includes(err.code)))) {
      throw notImplemented();
    }
    throw err;
  }
}

export const backupsApi = {
  list: () => guarded(async () => (await api<{ items: Backup[] }>(BACKUP_ENDPOINTS.list)).items),

  /** Lance une sauvegarde de la base ET des fichiers. Traitement asynchrone : la réponse arrive en « en_cours ». */
  create: () => guarded(() => api<Backup>(BACKUP_ENDPOINTS.create, { method: "POST", json: { include_database: true, include_files: true } })),

  /** Action dangereuse : n'est appelée qu'après la double confirmation de la fenêtre RestoreDialog. */
  restore: (backupId: string, confirmation: string) =>
    guarded(() => api<RestoreResult>(BACKUP_ENDPOINTS.restore, { method: "POST", json: { backup_id: backupId, confirmation } })),
};
