import { OPTIONS_ACCES, aujourdhui } from './regles.js'
import s from './Fiche.module.css'

/** Choix du niveau d'accès, avec la date de fin pour l'embargo. */
export default function ChoixAcces({ nom, acces, jusquau, onChange, erreurDate, disabled }) {
  const idDate = `${nom}-date`
  const idErreur = `${nom}-date-erreur`
  return (
    <fieldset className={s.choix} disabled={disabled}>
      <legend className={s.masque}>Niveau d'accès</legend>
      {OPTIONS_ACCES.map((o) => {
        const actif = acces === o.valeur
        return (
          <div key={o.valeur} className={`${s.option} ${actif ? s.optionActive : ''}`}>
            <label className={s.optionLigne}>
              <input
                type="radio"
                name={nom}
                value={o.valeur}
                checked={actif}
                onChange={() => onChange({ acces: o.valeur, embargo_until: o.valeur === 'embargo' ? jusquau : null })}
              />
              <span>
                <span className={s.optionLibelle}>{o.libelle}</span>
                <span className={s.optionAide}>{o.aide}</span>
              </span>
            </label>
            {o.valeur === 'embargo' && actif && (
              <div className={s.optionDate}>
                <label htmlFor={idDate}>Jusqu'au</label>
                <input
                  id={idDate}
                  type="date"
                  className={`${s.saisie} ${erreurDate ? s.saisieErreur : ''}`}
                  min={aujourdhui()}
                  value={jusquau ?? ''}
                  onChange={(e) => onChange({ acces: 'embargo', embargo_until: e.target.value || null })}
                  aria-invalid={!!erreurDate || undefined}
                  aria-describedby={erreurDate ? idErreur : undefined}
                  required
                />
                {erreurDate && (
                  <p id={idErreur} className={s.erreur}>
                    {erreurDate}
                  </p>
                )}
              </div>
            )}
          </div>
        )
      })}
    </fieldset>
  )
}
