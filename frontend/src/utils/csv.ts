/**
 * Génération CSV côté navigateur, à partir des lignes DÉJÀ autorisées et affichées.
 * Séparateur « ; » et BOM UTF-8 pour une ouverture correcte dans un tableur en français.
 * Protection contre l'injection de formules (=, +, -, @ en début de cellule).
 */
export type CsvColumn<T> = { header: string; value: (row: T) => string | number | null | undefined };

function cell(v: string | number | null | undefined): string {
  let s = v === null || v === undefined ? "" : String(v);
  if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[";\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function toCsv<T>(rows: T[], columns: CsvColumn<T>[], sep = ";"): string {
  const lines = [columns.map((c) => cell(c.header)).join(sep), ...rows.map((r) => columns.map((c) => cell(c.value(r))).join(sep))];
  return "﻿" + lines.join("\r\n") + "\r\n";
}

export function downloadCsv(filename: string, content: string): void {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
