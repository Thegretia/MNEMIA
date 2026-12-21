import { NO_YEAR_LABEL, type YearKey } from "../../utils/supervisions";

export type YearChoice = YearKey | "toutes";

/** Filtre « Toutes » + une puce par année présente dans les données reçues. */
export function YearFilter({ years, value, onChange }: { years: YearKey[]; value: YearChoice; onChange: (v: YearChoice) => void }) {
  const choices: YearChoice[] = ["toutes", ...years];
  return (
    <div className="year-filter" role="group" aria-label="Filtrer par année">
      {choices.map((c) => (
        <button key={String(c)} type="button" className="year-chip" aria-pressed={value === c} onClick={() => onChange(c)}>
          {c === "toutes" ? "Toutes" : c === "sans-annee" ? NO_YEAR_LABEL : c}
        </button>
      ))}
    </div>
  );
}
