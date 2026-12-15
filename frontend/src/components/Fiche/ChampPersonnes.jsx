import { X } from 'lucide-react'
import { useRef, useState } from 'react'
import s from './Fiche.module.css'

/**
 * Saisie d'une liste de personnes : chaque auteur ou encadrant est une
 * étiquette séparée. Entrée, virgule ou point-virgule ajoute le nom saisi ;
 * un clic sur un nom le remet en saisie pour le corriger.
 */
export default function ChampPersonnes({ id, valeur, onChange, incertain, invalide, decrit, disabled, placeholder }) {
  const [texte, setTexte] = useState('')
  const saisie = useRef(null)

  function ajouter(brut) {
    const noms = brut
      .split(/[,;]/)
      .map((n) => n.replace(/\s+/g, ' ').trim())
      .filter(Boolean)
    if (!noms.length) return
    const suivants = [...valeur]
    for (const nom of noms) {
      if (!suivants.some((n) => n.toLowerCase() === nom.toLowerCase())) suivants.push(nom)
    }
    onChange(suivants)
    setTexte('')
  }

  function retirer(index) {
    onChange(valeur.filter((_, i) => i !== index))
    saisie.current?.focus()
  }

  function corriger(index) {
    if (texte.trim()) ajouter(texte)
    setTexte(valeur[index])
    onChange(valeur.filter((_, i) => i !== index))
    saisie.current?.focus()
  }

  function auClavier(e) {
    if (e.key === 'Enter' || e.key === ',' || e.key === ';') {
      e.preventDefault()
      ajouter(texte)
    } else if (e.key === 'Backspace' && !texte && valeur.length) {
      e.preventDefault()
      corriger(valeur.length - 1)
    }
  }

  const classes = [s.saisie, s.personnes, incertain && s.saisieIncertaine, invalide && s.saisieErreur, disabled && s.personnesInactif]
    .filter(Boolean)
    .join(' ')

  return (
    // Le clic sur le cadre place le curseur dans la saisie (confort souris uniquement).
    <div className={classes} onClick={(e) => e.target === e.currentTarget && saisie.current?.focus()}>
      {valeur.map((nom, i) => (
        <span key={nom} className={s.personne}>
          <button
            type="button"
            className={s.personneNom}
            onClick={() => corriger(i)}
            disabled={disabled}
            title="Corriger ce nom"
          >
            {nom}
          </button>
          {!disabled && (
            <button type="button" className={s.personneRetirer} onClick={() => retirer(i)} aria-label={`Retirer ${nom}`}>
              <X size={15} aria-hidden />
            </button>
          )}
        </span>
      ))}
      {!disabled && (
        <input
          id={id}
          ref={saisie}
          className={s.personnesSaisie}
          value={texte}
          placeholder={placeholder ?? 'Ajouter une personne'}
          onChange={(e) => setTexte(e.target.value)}
          onKeyDown={auClavier}
          onBlur={() => ajouter(texte)}
          aria-describedby={decrit}
          aria-invalid={invalide || undefined}
          autoComplete="off"
        />
      )}
    </div>
  )
}
