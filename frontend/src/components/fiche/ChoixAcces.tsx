import type { AccesMemoire } from "../../api/memoires";
import { OPTIONS_ACCES, aujourdhui } from "../../utils/fiche";
import s from "./fiche.module.css";

type Props = {
  nom: string;
  valeur: AccesMemoire;
  onChange: (a: AccesMemoire) => void;
  erreurDate?: string | null;
  disabled?: boolean;
};

/** Choix du niveau d'accès (cartes radio), avec la date de fin pour l'embargo. */
export function ChoixAcces({ nom, valeur, onChange, erreurDate, disabled }: Props) {
  const idDate = `${nom}-date`;
  return (
    <fieldset className={s.choix} disabled={disabled}>
      <legend className="sr-only">Niveau d'accès</legend>
      {OPTIONS_ACCES.map((o) => {
        const actif = valeur.acces === o.valeur;
        return (
          <div key={o.valeur} className={`${s.option} ${actif ? s.optionActive : ""}`}>
            <label className={s.optionLigne}>
              <input
                type="radio"
                name={nom}
                value={o.valeur}
                checked={actif}
                onChange={() => onChange({ acces: o.valeur, embargo_until: o.valeur === "embargo" ? valeur.embargo_until : null })}
              />
              <span>
                <span className={s.optionLibelle}>{o.libelle}</span>
                <span className={s.optionAide}>{o.aide}</span>
              </span>
            </label>
            {o.valeur === "embargo" && actif && (
              <DateEmbargo
                id={idDate}
                valeur={valeur.embargo_until}
                erreur={erreurDate}
                onChange={(d) => onChange({ acces: "embargo", embargo_until: d })}
              />
            )}
          </div>
        );
      })}
    </fieldset>
  );
}

/** Date de fin d'embargo (obligatoire, dans le futur). */
export function DateEmbargo({ id, valeur, erreur, onChange, disabled }: {
  id: string; valeur: string | null; erreur?: string | null; onChange: (d: string | null) => void; disabled?: boolean;
}) {
  return (
    <div className={s.optionDate}>
      <label htmlFor={id}>Jusqu'au</label>
      <input
        id={id}
        type="date"
        className={`${s.saisie} ${erreur ? s.saisieErreur : ""}`}
        min={aujourdhui()}
        value={valeur ?? ""}
        onChange={(e) => onChange(e.target.value || null)}
        disabled={disabled}
        aria-invalid={!!erreur || undefined}
        aria-describedby={erreur ? `${id}-erreur` : undefined}
        required
      />
      {erreur && <p id={`${id}-erreur`} className={s.erreur} role="alert">{erreur}</p>}
    </div>
  );
}
