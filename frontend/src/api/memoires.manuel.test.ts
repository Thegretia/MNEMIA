import { describe, expect, it } from "vitest";
import { fakeServer, ok, refuse } from "../test/server";
import { ApiError } from "./client";
import { memoiresApi } from "./memoires";
import { ficheAVerifier } from "../test/memoiresFixtures";

const F = "/api/v1/staff/memories";
const fiche = {
  theme: "Thème de test", annee: "2025", filiere: "SDIA", auteurs: ["Awa Ngono"], encadrants: ["Pr. Test"], resume: "", acces: "normal", embargo_until: null,
} as never;

describe("saisie manuelle : doublon probable à la publication", () => {
  it("la fiche n'est créée qu'une fois ; l'erreur donne son identifiant pour continuer dessus", async () => {
    const { calls } = fakeServer({
      [`POST ${F}`]: ok({ ...ficheAVerifier, id: "42" }), [`PUT ${F}/42/pdf`]: ok({}), [`POST ${F}/42/review`]: ok({}),
      [`POST ${F}/42/publish`]: refuse(409, { message: "Doublon probable.", duplicates: [{ id: "6" }] }),
    });
    const err = await memoiresApi.creerManuellement(fiche, new File(["%PDF"], "m.pdf", { type: "application/pdf" }), true).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("doublon_probable");
    expect(err.detail.fiche_id).toBe("42");
    expect(calls.filter((c) => c.method === "POST" && c.path === F)).toHaveLength(1);
  });

  it("la confirmation du doublon est transmise au serveur", async () => {
    const { calls } = fakeServer({
      [`POST ${F}`]: ok({ ...ficheAVerifier, id: "42" }), [`PUT ${F}/42/pdf`]: ok({}), [`POST ${F}/42/review`]: ok({}), [`POST ${F}/42/publish`]: ok({}),
    });
    await memoiresApi.creerManuellement(fiche, new File(["%PDF"], "m.pdf", { type: "application/pdf" }), true, true);
    expect(calls.find((c) => c.path === `${F}/42/publish`)?.body).toEqual({ confirm_duplicate: true });
  });
});
