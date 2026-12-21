/**
 * DONNÉES DE TEST UNIQUEMENT. Ce fichier n'est importé que par des fichiers *.test.ts(x).
 * Comptes et sauvegardes fictifs : ils n'entrent jamais dans le build.
 */
import type { User } from "../api/auth";
import type { Backup } from "../api/backups";

export const adminUser: User = {
  id: 9, full_name: "Admin Test Gamma", email: "admin.test@example.test", profile: "enseignant",
  identifier: "Grade de test", roles: ["admin"], status: "active",
};

export const staffUser: User = {
  id: 8, full_name: "Personnel Test Delta", email: "personnel.test@example.test", profile: "enseignant",
  identifier: "Grade de test", roles: ["personnel"], status: "active",
};

const base: Backup = {
  id: "bk-test-1", created_at: "2026-12-14T02:00:00Z", status: "terminee",
  includes: { database: true, files: true }, size_bytes: 1610612736, files_count: 128,
  integrity_ok: true, created_by: "Admin Test Gamma", error: null,
};

export const okBackup: Backup = base;
export const olderBackup: Backup = { ...base, id: "bk-test-0", created_at: "2026-12-13T02:00:00Z", size_bytes: 1500000000 };
export const failedBackup: Backup = { ...base, id: "bk-test-2", created_at: "2026-12-14T10:00:00Z", status: "echouee", integrity_ok: null, size_bytes: null, files_count: null, error: "Espace disque insuffisant." };
export const runningBackup: Backup = { ...base, id: "bk-test-3", created_at: "2026-12-15T09:00:00Z", status: "en_cours", integrity_ok: null, size_bytes: null, files_count: null };
export const corruptBackup: Backup = { ...base, id: "bk-test-4", created_at: "2026-12-12T02:00:00Z", integrity_ok: false };
