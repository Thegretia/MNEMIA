import type { ReactNode } from "react";
import { IconAlert, IconCheck, IconXCircle } from "./Icon";

export type AlertKind = "ok" | "error" | "warn";

/**
 * Message d'état accessible (succès, erreur, fonction indisponible).
 * Reprend les classes .alert existantes ; l'état est porté par une icône ET un texte, jamais par la couleur seule.
 */
export function StatusAlert({ kind, children, id }: { kind: AlertKind; children: ReactNode; id?: string }) {
  const icon = kind === "ok" ? <IconCheck size={20} aria-hidden /> : kind === "error" ? <IconXCircle size={20} aria-hidden /> : <IconAlert size={20} aria-hidden />;
  const prefix = kind === "ok" ? "Succès : " : kind === "error" ? "Erreur : " : "Information : ";
  return (
    <div id={id} className={`alert alert--${kind}`} role={kind === "error" ? "alert" : "status"}>
      {icon}
      <div><span className="sr-only">{prefix}</span>{children}</div>
    </div>
  );
}
