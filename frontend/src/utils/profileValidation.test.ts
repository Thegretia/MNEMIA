import { describe, expect, it } from "vitest";
import { changedFields, validatePassword, validateProfile } from "./profileValidation";

describe("validation du profil", () => {
  it("exige nom et identifiant, avec le bon libellé selon le profil", () => {
    expect(validateProfile({ full_name: " ", identifier: "" }, "etudiant")).toEqual({
      full_name: "Saisissez votre nom complet.", identifier: "Saisissez votre matricule.",
    });
    expect(validateProfile({ full_name: "Ab", identifier: "" }, "enseignant").identifier).toBe("Saisissez votre grade.");
  });
  it("n'envoie que les champs modifiés, espaces normalisés", () => {
    expect(changedFields({ full_name: "A B", identifier: "X1" }, { full_name: " A  B ", identifier: "X2" })).toEqual({ identifier: "X2" });
  });
  it("applique la règle de mot de passe déjà définie côté serveur", () => {
    const base = { current_password: "ancien1", new_password_confirm: "" };
    expect(validatePassword({ ...base, new_password: "court1" }).new_password).toBe("Au moins 10 caractères.");
    expect(validatePassword({ ...base, new_password: "sanschiffre" }).new_password).toBe("Utilisez au moins une lettre et un chiffre.");
    expect(validatePassword({ ...base, new_password: "valide12345", new_password_confirm: "valide12345" })).toEqual({});
  });
});
