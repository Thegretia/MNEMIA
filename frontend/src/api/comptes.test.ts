import { describe, expect, it } from "vitest";
import { requestPasswordReset, resetPassword } from "../services/authApi";
import { fakeServer, ok, refuse } from "../test/server";
import { authApi } from "./auth";

const inscription = { full_name: "Nom Test", email: "a@example.test", password: "MotDePasse2026", password_confirm: "MotDePasse2026" };

describe("Comptes : routes et champs du backend (/api/v1/auth)", () => {
  it("inscription : matricule pour un étudiant, grade pour un enseignant", async () => {
    const { calls } = fakeServer({ "POST /api/v1/auth/register": ok({ email: inscription.email }) });
    await authApi.register({ ...inscription, profile: "etudiant", identifier: "21X" });
    await authApi.register({ ...inscription, profile: "enseignant", identifier: "Assistant" });
    const commun = { full_name: "Nom Test", email: "a@example.test", password: "MotDePasse2026" };
    expect(calls.map((c) => c.body)).toEqual([
      { ...commun, profile_type: "student", matricule: "21X" },
      { ...commun, profile_type: "teacher", grade: "Assistant" },
    ]);
  });

  it("inscription refusée : l'erreur du matricule revient sur le champ de l'écran", async () => {
    fakeServer({ "POST /api/v1/auth/register": refuse(422, [{ loc: ["body", "matricule"], msg: "String should have at most 80 characters" }]) });
    await expect(authApi.register({ ...inscription, profile: "etudiant", identifier: "x" }))
      .rejects.toMatchObject({ status: 422, detail: { fields: { identifier: "Valeur invalide." } } });
  });

  it("confirmation : lien refusé, on propose d'en renvoyer un", async () => {
    fakeServer({ "POST /api/v1/auth/email/confirm": refuse(400, "Lien invalide ou expiré.") });
    await expect(authApi.confirm("jeton-de-test")).rejects.toMatchObject({ code: "token_expired", message: "Lien invalide ou expiré." });
  });

  it("mot de passe oublié puis réinitialisation", async () => {
    const { calls } = fakeServer({ "POST /api/v1/auth/password/forgot": ok({}), "POST /api/v1/auth/password/reset": ok({}) });
    await requestPasswordReset("a@example.test");
    await resetPassword("jeton-de-test", "MotDePasse2026");
    expect(calls[1].body).toEqual({ token: "jeton-de-test", new_password: "MotDePasse2026" });
  });

  it.each([
    [400, "Lien invalide ou expiré.", "TOKEN_INVALID"],
    [422, [{ loc: ["body", "token"], msg: "trop court" }], "TOKEN_INVALID"],
    [422, [{ loc: ["body"], msg: "Value error, Mot de passe trop faible." }], "WEAK_PASSWORD"],
  ])("réinitialisation refusée (%i) : code attendu par l'écran", async (status, detail, code) => {
    fakeServer({ "POST /api/v1/auth/password/reset": refuse(status, detail) });
    await expect(resetPassword("jeton-de-test", "MotDePasse2026")).rejects.toMatchObject({ code });
  });
});
