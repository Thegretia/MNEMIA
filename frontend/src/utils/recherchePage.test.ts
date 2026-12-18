import { describe, expect, it } from "vitest";
import { controlerPageRecherche } from "./recherchePage";

const fichier = (nom: string, type: string, taille = 1000) => {
  const f = new File(["x"], nom, { type });
  Object.defineProperty(f, "size", { value: taille });
  return f;
};

describe("controlerPageRecherche", () => {
  it("accepte un PDF, un JPG et un PNG", () => {
    expect(controlerPageRecherche(fichier("garde.pdf", "application/pdf"))).toBeNull();
    expect(controlerPageRecherche(fichier("garde.jpg", "image/jpeg"))).toBeNull();
    expect(controlerPageRecherche(fichier("garde.png", "image/png"))).toBeNull();
  });

  it("refuse un autre format", () => {
    expect(controlerPageRecherche(fichier("notes.txt", "text/plain"))).toMatch(/Format non accepté/);
  });

  it("refuse un fichier vide", () => {
    expect(controlerPageRecherche(fichier("garde.png", "image/png", 0))).toMatch(/vide/);
  });

  it("refuse un fichier de plus de 50 Mo", () => {
    expect(controlerPageRecherche(fichier("garde.pdf", "application/pdf", 51 * 1024 * 1024))).toMatch(/50 Mo/);
  });

  it("signale l'absence de fichier", () => {
    expect(controlerPageRecherche(null)).toBe("Choisissez un fichier.");
  });
});
