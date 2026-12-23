import { describe, expect, it } from "vitest";
import { isPasswordValid, passwordProblem } from "./passwordRules";

describe("règle de mot de passe (identique au serveur : 10 à 128 caractères, lettre + chiffre)", () => {
  it("refuse un mot de passe de 8 ou 9 caractères, que l'ancienne règle acceptait", () => {
    expect(passwordProblem("Abcdefg1")).toBe("Au moins 10 caractères.");
    expect(passwordProblem("Abcdefgh1")).toBe("Au moins 10 caractères.");
  });
  it("accepte une lettre minuscule seule avec un chiffre (pas de majuscule exigée)", () => {
    expect(passwordProblem("motdepasse12")).toBeNull();
    expect(isPasswordValid("motdepasse12")).toBe(true);
  });
  it("refuse sans chiffre, sans lettre, avec espace en bordure ou trop long", () => {
    expect(passwordProblem("motdepassesansrien")).toMatch(/lettre et un chiffre/);
    expect(passwordProblem("1234567890123")).toMatch(/lettre et un chiffre/);
    expect(passwordProblem(" motdepasse12")).toBe("Pas d'espace au début ni à la fin.");
    expect(passwordProblem("a1".repeat(65))).toBe("128 caractères au maximum.");
  });
  it("refuse de reprendre l'adresse électronique", () => {
    expect(passwordProblem("jean.dupont1", "jean.dupont1@enspd.cm")).toBe("Ne reprenez pas votre adresse électronique.");
  });
});
