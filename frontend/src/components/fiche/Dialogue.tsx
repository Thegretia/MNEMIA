import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import s from "./fiche.module.css";

type Props = { ouvert: boolean; onFermer: () => void; titre: ReactNode; large?: boolean; children: ReactNode };

/** Fenêtre modale : élément <dialog> natif (focus piégé, fermeture par Échap). */
export function Dialogue({ ouvert, onFermer, titre, large, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const idTitre = useId();

  useEffect(() => {
    const d = ref.current;
    // jsdom (tests) ne connaît pas showModal : on retombe alors sur l'attribut open.
    if (!d) return;
    if (ouvert && !d.open) {
      if (typeof d.showModal === "function") d.showModal();
      else d.setAttribute("open", "");
    }
    if (!ouvert && d.open) {
      if (typeof d.close === "function") d.close();
      else d.removeAttribute("open");
    }
  }, [ouvert]);

  return (
    <dialog
      ref={ref}
      className={`${s.dialogue} ${large ? s.dialogueLarge : ""}`}
      aria-labelledby={idTitre}
      onCancel={(e) => { e.preventDefault(); onFermer(); }}
    >
      {ouvert && (
        <div className={s.dialogueCorps}>
          <h2 id={idTitre} className={s.dialogueTitre}>
            {titre}
            <button type="button" className={`${s.btn} ${s.btnIcone}`} onClick={onFermer} aria-label="Fermer">
              <X size={20} aria-hidden />
            </button>
          </h2>
          {children}
        </div>
      )}
    </dialog>
  );
}
