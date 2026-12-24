import type { ReactNode } from "react";
import type { ChampFiche, EtatChamp, Filiere } from "../../api/memoires";
import { anneeMax, ANNEE_MIN, THEME_MAX, type Erreurs, type ValeursFiche } from "../../utils/fiche";
import { ChampPersonnes } from "./ChampPersonnes";
import { PastilleEtat } from "./Pastilles";
import s from "./fiche.module.css";

export type EtatsChamps = Record<ChampFiche, { etat: EtatChamp; message: string | null }>;

type Props = {
  prefixe: string;
  valeurs: ValeursFiche;
  onChange: <K extends keyof ValeursFiche>(cle: K, valeur: ValeursFiche[K]) => void;
  erreurs?: Erreurs;
  /** Revue uniquement : pastille Détecté / Incertain / Vide / Corrigé et explication de chaque champ. */
  etats?: EtatsChamps;
  filieres: Filiere[];
  disabled?: boolean;
  /** Revue uniquement : champ en cours d'édition, pour surligner sa zone sur la page de garde. */
  onActif?: (cle: ChampFiche | null) => void;
};

type Rendu = { incertain: boolean; invalide: boolean; decrit?: string };

/** Champs de la fiche : thème, auteurs, encadrants, année, filière, résumé. */
export function ChampsFiche({ prefixe, valeurs, onChange, erreurs = {}, etats, filieres, disabled, onActif }: Props) {
  const id = (c: string) => `${prefixe}-${c}`;

  // Appelé comme une fonction (et non <Cadre />) : les champs ne sont pas recréés à chaque frappe.
  function cadre(cle: ChampFiche, libelle: string, champ: (r: Rendu) => ReactNode, aide?: string) {
    const etat = etats?.[cle];
    const erreur = erreurs[cle];
    const explication = etat && (etat.etat === "incertain" || etat.etat === "vide") ? etat.message : null;
    const message = erreur ?? explication ?? aide;
    const classe = erreur ? s.erreur : etat?.etat === "incertain" ? `${s.aide} ${s.aideIncertaine}` : s.aide;
    return (
      <div className={s.champ} onFocus={() => onActif?.(cle)} onBlur={() => onActif?.(null)}>
        <div className={s.champLigne}>
          <label className={s.label} htmlFor={id(cle)}>{libelle}</label>
          {etat && <PastilleEtat etat={etat.etat} />}
        </div>
        {champ({ incertain: etat?.etat === "incertain", invalide: !!erreur, decrit: message ? id(`${cle}-aide`) : undefined })}
        {message && <p id={id(`${cle}-aide`)} className={classe} role={erreur ? "alert" : undefined}>{message}</p>}
      </div>
    );
  }

  const classe = ({ incertain, invalide }: Rendu) =>
    [s.saisie, incertain && s.saisieIncertaine, invalide && s.saisieErreur].filter(Boolean).join(" ");
  const aria = (r: Rendu) => ({ "aria-invalid": r.invalide || undefined, "aria-describedby": r.decrit });

  return (
    <>
      {cadre("theme", "Thème", (r) => (
        <textarea id={id("theme")} className={classe(r)} rows={2} maxLength={THEME_MAX} value={valeurs.theme}
          onChange={(e) => onChange("theme", e.target.value)} disabled={disabled} {...aria(r)} />
      ))}
      {cadre("auteurs", "Auteurs", (r) => (
        <ChampPersonnes id={id("auteurs")} valeur={valeurs.auteurs} onChange={(v) => onChange("auteurs", v)} disabled={disabled} {...r} />
      ), etats ? "Chaque auteur est enregistré séparément." : undefined)}
      {cadre("encadrants", "Encadrants", (r) => (
        <ChampPersonnes id={id("encadrants")} valeur={valeurs.encadrants} onChange={(v) => onChange("encadrants", v)} disabled={disabled} {...r} />
      ))}
      <div className={s.grille2}>
        {cadre("annee", "Année", (r) => (
          <input id={id("annee")} className={classe(r)} type="number" inputMode="numeric" min={ANNEE_MIN} max={anneeMax()}
            value={valeurs.annee} onChange={(e) => onChange("annee", e.target.value)} disabled={disabled} {...aria(r)} />
        ))}
        {cadre("filiere", "Filière", (r) => (
          <select id={id("filiere")} className={classe(r)} value={valeurs.filiere}
            onChange={(e) => onChange("filiere", e.target.value)} disabled={disabled} {...aria(r)}>
            <option value="">Choisir une filière</option>
            {filieres.map((f) => <option key={f.code} value={f.code}>{f.libelle}</option>)}
          </select>
        ))}
      </div>
      {cadre("resume", "Résumé", (r) => (
        <textarea id={id("resume")} className={classe(r)} rows={4} placeholder="Aucun résumé" value={valeurs.resume}
          onChange={(e) => onChange("resume", e.target.value)} disabled={disabled} aria-describedby={r.decrit} />
      ))}
    </>
  );
}
