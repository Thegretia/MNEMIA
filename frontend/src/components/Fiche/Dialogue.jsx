import { X } from 'lucide-react'
import { useEffect, useId, useRef } from 'react'
import s from './Fiche.module.css'

/**
 * Boîte de dialogue modale (élément <dialog> natif : focus piégé,
 * fermeture par Échap). Le contenu reçoit le style de la page parente.
 */
export default function Dialogue({ ouvert, onFermer, titre, large, children }) {
  const ref = useRef(null)
  const idTitre = useId()

  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (ouvert && !d.open) d.showModal()
    if (!ouvert && d.open) d.close()
  }, [ouvert])

  return (
    <dialog
      ref={ref}
      className={`${s.dialogue} ${large ? s.dialogueLarge : ''}`}
      aria-labelledby={idTitre}
      onCancel={(e) => {
        e.preventDefault()
        onFermer()
      }}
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
  )
}
