import ChampPersonnes from './ChampPersonnes.jsx'
import { EtatChamp } from './Pastilles.jsx'
import { anneeMax } from './regles.js'
import s from './Fiche.module.css'

/**
 * Champs de la fiche : thème, auteurs, encadrants, année, filière, résumé.
 *
 * valeurs  : { theme, auteurs, encadrants, annee, filiere, resume }
 * etats    : (revue uniquement) { champ: { etat, message } } ; affiche la pastille
 *            Détecté / Incertain / Vide / Corrigé et l'explication.
 * onActif  : (revue uniquement) champ en cours d'édition, pour surligner sa zone.
 */
export default function ChampsFiche({ prefixe, valeurs, onChange, erreurs = {}, etats, filieres, disabled, onActif }) {
  const id = (c) => `${prefixe}-${c}`

  function Cadre({ cle, libelle, aide, children }) {
    const etat = etats?.[cle]
    const erreur = erreurs[cle]
    const message = erreur ?? (etat?.etat === 'incertain' || etat?.etat === 'vide' ? etat?.message : null) ?? aide
    const classeMessage = erreur ? s.erreur : etat?.etat === 'incertain' ? `${s.aide} ${s.aideIncertaine}` : s.aide
    return (
      <div className={s.champ} onFocus={() => onActif?.(cle)} onBlur={() => onActif?.(null)}>
        <div className={s.champLigne}>
          <label className={s.label} htmlFor={id(cle)}>
            {libelle}
          </label>
          {etat && <EtatChamp etat={etat.etat} />}
        </div>
        {children({
          incertain: etat?.etat === 'incertain',
          invalide: !!erreur,
          decrit: message ? id(`${cle}-aide`) : undefined,
        })}
        {message && (
          <p id={id(`${cle}-aide`)} className={classeMessage} role={erreur ? 'alert' : undefined}>
            {message}
          </p>
        )}
      </div>
    )
  }

  const classe = ({ incertain, invalide }) =>
    [s.saisie, incertain && s.saisieIncertaine, invalide && s.saisieErreur].filter(Boolean).join(' ')

  // Cadre est appelé comme une fonction (et non <Cadre/>) pour ne pas recréer
  // les champs à chaque frappe, ce qui ferait perdre le focus.
  return (
    <>
      {Cadre({
        cle: 'theme',
        libelle: 'Thème',
        children: (p) => (
          <textarea
            id={id('theme')}
            className={classe(p)}
            rows={2}
            maxLength={300}
            value={valeurs.theme}
            onChange={(e) => onChange('theme', e.target.value)}
            disabled={disabled}
            aria-invalid={p.invalide || undefined}
            aria-describedby={p.decrit}
          />
        ),
      })}
      {Cadre({
        cle: 'auteurs',
        libelle: 'Auteurs',
        aide: etats ? 'Chaque auteur est enregistré séparément.' : null,
        children: (p) => (
          <ChampPersonnes
            id={id('auteurs')}
            valeur={valeurs.auteurs}
            onChange={(v) => onChange('auteurs', v)}
            disabled={disabled}
            {...p}
          />
        ),
      })}
      {Cadre({
        cle: 'encadrants',
        libelle: 'Encadrants',
        children: (p) => (
          <ChampPersonnes
            id={id('encadrants')}
            valeur={valeurs.encadrants}
            onChange={(v) => onChange('encadrants', v)}
            disabled={disabled}
            {...p}
          />
        ),
      })}
      <div className={s.grille2}>
        {Cadre({
          cle: 'annee',
          libelle: 'Année',
          children: (p) => (
            <input
              id={id('annee')}
              className={classe(p)}
              type="number"
              inputMode="numeric"
              min={1980}
              max={anneeMax()}
              value={valeurs.annee}
              onChange={(e) => onChange('annee', e.target.value)}
              disabled={disabled}
              aria-invalid={p.invalide || undefined}
              aria-describedby={p.decrit}
            />
          ),
        })}
        {Cadre({
          cle: 'filiere',
          libelle: 'Filière',
          children: (p) => (
            <select
              id={id('filiere')}
              className={classe(p)}
              value={valeurs.filiere}
              onChange={(e) => onChange('filiere', e.target.value)}
              disabled={disabled}
              aria-invalid={p.invalide || undefined}
              aria-describedby={p.decrit}
            >
              <option value="">Choisir une filière</option>
              {filieres.map((f) => (
                <option key={f.code} value={f.code}>
                  {f.libelle}
                </option>
              ))}
            </select>
          ),
        })}
      </div>
      {Cadre({
        cle: 'resume',
        libelle: 'Résumé',
        children: (p) => (
          <textarea
            id={id('resume')}
            className={classe(p)}
            rows={4}
            placeholder="Aucun résumé"
            value={valeurs.resume}
            onChange={(e) => onChange('resume', e.target.value)}
            disabled={disabled}
            aria-describedby={p.decrit}
          />
        ),
      })}
    </>
  )
}
