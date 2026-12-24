import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { adminUser, staffUser } from "../../test/backupsFixtures";
import { session, studentUser } from "../../test/fixtures";
import { ficheAVerifier, ficheDoublon, ficheVide, references } from "../../test/memoiresFixtures";
import { renderApp } from "../../test/renderApp";
import { fakeServer, ok, refuse } from "../../test/server";

const ME = "GET /api/v1/auth/me";
const REFS = "GET /api/v1/references";
const F = "/api/v1/staff/memories";
const ficheAvecDoublon = {
  [`GET ${F}/1`]: ok(ficheAVerifier), [`GET ${F}/1/duplicates`]: ok([{ id: "6" }]), [`GET ${F}/6`]: ok(ficheDoublon),
};

describe("Interface 15 · Revue de fiche", () => {
  it("refuse l'accès à un étudiant (page 403), sans appeler les routes des mémoires", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)) });
    renderApp("/revue/1");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.startsWith(F))).toBe(false);
  });

  it("backend absent : annonce « non disponible côté serveur »", async () => {
    fakeServer({ [ME]: ok(session(staffUser)) });
    renderApp("/revue/1");
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
  });

  it("affiche la fiche proposée : champs vides, doublon", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), ...ficheAvecDoublon });
    renderApp("/revue/1");
    expect(await screen.findByDisplayValue("Thème de test détecté")).toBeInTheDocument();
    expect(screen.getByText(/« Thème déjà publié » \(2025\)/)).toBeInTheDocument();
    expect(screen.getAllByText("Vide")).toHaveLength(3); // légende, filière, résumé
  });

  it("un champ modifié passe à « Corrigé » et chaque personne est saisie séparément", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), ...ficheAvecDoublon });
    renderApp("/revue/1");
    const saisie = await screen.findByLabelText("Encadrants");
    await userEvent.click(screen.getByRole("button", { name: "Encadrant Test Btea" }));
    expect(saisie).toHaveValue("Encadrant Test Btea");
    await userEvent.clear(saisie);
    await userEvent.type(saisie, "Encadrant Test Beta{Enter}Second Encadrant{Enter}");
    expect(screen.getByRole("button", { name: "Retirer Encadrant Test Beta" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retirer Second Encadrant" })).toBeInTheDocument();
    const champ = saisie.closest("div[class*='champ']") as HTMLElement;
    expect(within(champ).getByText("Corrigé")).toBeInTheDocument();
  });

  it("publier une fiche incomplète : erreurs sous les champs, aucune requête de publication", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${F}/2`]: ok(ficheVide), [`GET ${F}/2/duplicates`]: ok([]) });
    renderApp("/revue/2");
    await userEvent.click(await screen.findByRole("button", { name: /Publier la fiche/ }));
    expect(screen.getByText("Saisissez le thème du mémoire.")).toBeInTheDocument();
    expect(screen.getByText("Ajoutez au moins un auteur.")).toBeInTheDocument();
    expect(screen.getByText("Choisissez une filière.")).toBeInTheDocument();
    expect(calls.some((c) => c.method !== "GET")).toBe(false);
  });

  it("doublon probable : demande une confirmation, puis enregistre, règle l'accès, approuve et publie", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references), ...ficheAvecDoublon,
      [`PATCH ${F}/1`]: ok(ficheAVerifier), [`PATCH ${F}/1/access`]: ok({}),
      [`POST ${F}/1/review`]: ok({}), [`POST ${F}/1/publish`]: ok({}),
    });
    renderApp("/revue/1");
    await userEvent.selectOptions(await screen.findByLabelText("Filière"), "SDIA");
    await userEvent.selectOptions(screen.getByLabelText("Accès"), "confidentiel");
    await userEvent.click(screen.getByRole("button", { name: /Publier la fiche/ }));
    expect(await screen.findByText("Publier malgré le doublon probable ?")).toBeInTheDocument();
    expect(calls.some((c) => c.method !== "GET")).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: /Publier quand même/ }));
    expect(await screen.findByText(/est maintenant visible dans le catalogue/)).toBeInTheDocument();
    expect(calls.filter((c) => c.method !== "GET").map((c) => [c.path, c.body])).toEqual([
      [`${F}/1`, {
        theme: "Thème de test détecté", abstract: null, year: 2026, program_code: "SDIA",
        authors: ["Auteur Test Alpha"], supervisors: ["Encadrant Test Btea"],
      }],
      [`${F}/1/access`, { access_level: "confidential", embargo_until: null }],
      [`${F}/1/review`, { status: "approved", comment: null }],
      [`${F}/1/publish`, { confirm_duplicate: true }],
    ]);
  });

  it("doublon découvert par le serveur au moment de publier : demande la confirmation", async () => {
    fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${F}/1`]: ok(ficheAVerifier), [`GET ${F}/1/duplicates`]: ok([]),
      [`PATCH ${F}/1`]: ok(ficheAVerifier), [`POST ${F}/1/review`]: ok({}),
      [`POST ${F}/1/publish`]: refuse(409, { message: "Doublon probable : confirmez pour publier quand même.", duplicates: [{ id: "6" }] }),
    });
    renderApp("/revue/1");
    await userEvent.selectOptions(await screen.findByLabelText("Filière"), "SDIA");
    await userEvent.click(screen.getByRole("button", { name: /Publier la fiche/ }));
    expect(await screen.findByText("Publier malgré le doublon probable ?")).toBeInTheDocument();
  });

  it("refuser avec un motif", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(adminUser)), [REFS]: ok(references), ...ficheAvecDoublon,
      [`POST ${F}/1/review`]: ok({}),
    });
    renderApp("/revue/1");
    await userEvent.click(await screen.findByRole("button", { name: /^Refuser$/ }));
    await userEvent.type(screen.getByLabelText("Motif (facultatif)"), "Hors périmètre");
    await userEvent.click(screen.getByRole("button", { name: "Refuser la fiche" }));
    expect(await screen.findByText(/a quitté la file de revue/)).toBeInTheDocument();
    expect(calls.find((c) => c.path === `${F}/1/review`)?.body).toEqual({ status: "rejected", comment: "Hors périmètre" });
  });

  it("affiche l'erreur du serveur, et « introuvable » pour un 404", async () => {
    fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references),
      [`GET ${F}/9`]: refuse(404, "Fiche introuvable."),
    });
    renderApp("/revue/9");
    expect(await screen.findByRole("heading", { name: "Fiche introuvable" })).toBeInTheDocument();
    expect(screen.getByText("Fiche introuvable.")).toBeInTheDocument();
  });
});
