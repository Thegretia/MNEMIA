import type { SupervisedThesis } from "../api/supervisions";

export type YearKey = number | "sans-annee";
export type YearGroup = { key: YearKey; label: string; items: SupervisedThesis[] };

export const NO_YEAR_LABEL = "Année non renseignée";

const keyOf = (t: SupervisedThesis): YearKey => (typeof t.annee === "number" ? t.annee : "sans-annee");

/** Groupes par année, de la plus récente à la plus ancienne ; les fiches sans année à la fin. */
export function groupByYear(items: SupervisedThesis[]): YearGroup[] {
  const map = new Map<YearKey, SupervisedThesis[]>();
  for (const t of items) {
    const k = keyOf(t);
    map.set(k, [...(map.get(k) ?? []), t]);
  }
  return [...map.entries()]
    .sort(([a], [b]) => (a === "sans-annee" ? 1 : b === "sans-annee" ? -1 : b - a))
    .map(([key, list]) => ({ key, label: key === "sans-annee" ? NO_YEAR_LABEL : String(key), items: list }));
}

/** Années proposées dans le filtre : uniquement celles présentes dans les données reçues. */
export const availableYears = (items: SupervisedThesis[]): YearKey[] => groupByYear(items).map((g) => g.key);

export const filterByYear = (items: SupervisedThesis[], year: YearKey | "toutes") =>
  year === "toutes" ? items : items.filter((t) => keyOf(t) === year);

export const countLabel = (n: number) => `${n} mémoire${n > 1 ? "s" : ""}`;

export const authorsLabel = (t: SupervisedThesis) => (t.auteurs.length ? t.auteurs.join(", ") : "Auteur non renseigné");
