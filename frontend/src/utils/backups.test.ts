import { describe, expect, it } from "vitest";
import { corruptBackup, failedBackup, okBackup, olderBackup, runningBackup } from "../test/backupsFixtures";
import { canRestore, formatSize, hasRunningBackup, restoreBlockReason, sortBackups } from "./backups";

describe("utils/backups", () => {
  it("formate les tailles en français", () => {
    expect(formatSize(512)).toBe("512 octets");
    expect(formatSize(1536)).toBe("1,5 Ko");
    expect(formatSize(1610612736)).toBe("1,5 Go");
    expect(formatSize(null)).toBe("Taille inconnue");
  });

  it("n'autorise la restauration que d'une sauvegarde terminée, complète et intègre", () => {
    expect(canRestore(okBackup)).toBe(true);
    expect(restoreBlockReason(failedBackup)).toMatch(/échouée/);
    expect(restoreBlockReason(runningBackup)).toMatch(/en cours/);
    expect(restoreBlockReason(corruptBackup)).toMatch(/empreinte incorrecte/);
    expect(restoreBlockReason({ ...okBackup, includes: { database: true, files: false } })).toMatch(/incomplète/);
    expect(restoreBlockReason({ ...okBackup, integrity_ok: null })).toMatch(/pas encore vérifiée/);
  });

  it("trie du plus récent au plus ancien et détecte une sauvegarde en cours", () => {
    expect(sortBackups([olderBackup, runningBackup, okBackup]).map((b) => b.id)).toEqual(["bk-test-3", "bk-test-1", "bk-test-0"]);
    expect(hasRunningBackup([okBackup])).toBe(false);
    expect(hasRunningBackup([okBackup, runningBackup])).toBe(true);
  });
});
