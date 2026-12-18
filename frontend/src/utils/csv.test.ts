import { describe, expect, it } from "vitest";
import { toCsv } from "./csv";

describe("toCsv", () => {
  it("échappe guillemets et séparateurs, neutralise les formules, ajoute le BOM", () => {
    const csv = toCsv([{ a: 'Titre "cité"; suite', b: "=SOMME(A1)" }], [
      { header: "A", value: (r) => r.a },
      { header: "B", value: (r) => r.b },
    ]);
    expect(csv.startsWith("﻿")).toBe(true);
    expect(csv).toBe('﻿A;B\r\n"Titre ""cité""; suite";\'=SOMME(A1)\r\n');
  });
});
