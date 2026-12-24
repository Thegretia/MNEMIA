import { describe, expect, it } from "vitest";
import { theses } from "../test/supervisionsFixtures";
import { availableYears, countLabel, filterByYear, groupByYear } from "./supervisions";

describe("utilitaires des encadrements", () => {
  it("groupe par année décroissante, fiches sans année en dernier", () => {
    expect(groupByYear(theses).map((g) => [g.label, g.items.length])).toEqual([["2026", 2], ["2024", 1], ["Année non renseignée", 1]]);
  });
  it("ne propose que les années présentes", () => {
    expect(availableYears(theses)).toEqual([2026, 2024, "sans-annee"]);
    expect(availableYears([])).toEqual([]);
  });
  it("filtre et compte", () => {
    expect(filterByYear(theses, 2024)).toHaveLength(1);
    expect(filterByYear(theses, "toutes")).toHaveLength(4);
    expect(countLabel(1)).toBe("1 mémoire");
    expect(countLabel(2)).toBe("2 mémoires");
  });
});
