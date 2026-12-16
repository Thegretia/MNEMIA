import { describe, expect, it } from "vitest";
import { ajouterNoms, anneeMax, controlerPdf, erreurEmbargo, erreursFiche, formaterTaille, versFiche, versValeurs } from "./fiche";

const complete = { theme: "Un thème", auteurs: ["A"], encadrants: ["B"], annee: 2025, filiere: "GL", resume: "" };

describe("erreursFiche", () => {
  it("accepte une fiche complète", () => {
    expect(erreursFiche(complete, { complete: true })).toEqual({});
  });

  it("exige tous les champs pour publier", () => {
    const e = erreursFiche({ theme: " ", auteurs: [], encadrants: [], annee: null, filiere: null, resume: "" }, { complete: true });
    expect(Object.keys(e).sort()).toEqual(["annee", "auteurs", "encadrants", "filiere", "theme"]);
  });

  it("laisse un brouillon incomplet, mais refuse une année hors limites", () => {
    expect(erreursFiche({ ...complete, auteurs: [], annee: null }, { complete: false })).toEqual({});
    expect(erreursFiche({ ...complete, annee: anneeMax() + 1 }, { complete: false }).annee).toMatch(/comprise entre/);
    expect(erreursFiche({ ...complete, annee: 20.5 }, { complete: false }).annee).toMatch(/valide/);
  });
});

describe("erreurEmbargo", () => {
  it("n'impose une date qu'à l'embargo, et dans le futur", () => {
    expect(erreurEmbargo("normal", null)).toBeNull();
    expect(erreurEmbargo("embargo", null)).toMatch(/Choisissez/);
    expect(erreurEmbargo("embargo", "2000-01-01")).toMatch(/futur/);
    expect(erreurEmbargo("embargo", "2999-01-01")).toBeNull();
  });
});

describe("controlerPdf", () => {
  it("refuse un autre format, un fichier vide ou trop lourd", () => {
    expect(controlerPdf(new File(["x"], "notes.docx"))).toMatch(/PDF/);
    expect(controlerPdf(new File([], "vide.pdf", { type: "application/pdf" }))).toMatch(/vide/);
    const lourd = new File(["x"], "gros.pdf", { type: "application/pdf" });
    Object.defineProperty(lourd, "size", { value: 51 * 1024 * 1024 });
    expect(controlerPdf(lourd)).toMatch(/50 Mo/);
    expect(controlerPdf(new File(["%PDF"], "ok.pdf", { type: "application/pdf" }))).toBeNull();
  });
});

describe("noms et conversions", () => {
  it("ajoute chaque personne séparément, sans doublon", () => {
    expect(ajouterNoms(["Alpha Test"], "  beta   test ; alpha test, Gamma")).toEqual(["Alpha Test", "beta test", "Gamma"]);
  });

  it("convertit le formulaire dans les deux sens", () => {
    const v = versValeurs({ ...complete, filiere: { code: "GL", libelle: "Génie Logiciel", affichage: "GL" } });
    expect(v.annee).toBe("2025");
    expect(v.filiere).toBe("GL");
    expect(versFiche({ ...v, annee: "", theme: "  T  " })).toMatchObject({ annee: null, theme: "T" });
  });

  it("formate une taille de fichier", () => {
    expect(formaterTaille(2_700_000)).toBe("2,6 Mo");
    expect(formaterTaille(10_000)).toBe("10 Ko");
  });
});
