import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { adminUser, staffUser } from "../test/backupsFixtures";
import { session } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fakeServer, ok, refuse } from "../test/server";

const ME = "GET /api/v1/auth/me";

describe("Connexion et accès", () => {
  it("connexion refusée (401 sans détail précis) : message clair, pas d'erreur technique", async () => {
    fakeServer({ [ME]: refuse(401, "Non authentifié."), "POST /api/v1/auth/login": refuse(401, "Identifiants invalides ou compte indisponible.") });
    renderApp("/connexion", { loggedIn: false });
    await userEvent.type(await screen.findByLabelText("Adresse électronique"), "a@example.test");
    await userEvent.type(screen.getByLabelText("Mot de passe"), "MotDePasse2026");
    await userEvent.click(screen.getByRole("button", { name: /Se connecter/ }));
    expect(await screen.findByText(/Adresse ou mot de passe incorrect, ou compte pas encore activé/)).toBeInTheDocument();
  });

  it("un administrateur qui n'est pas enseignant n'entre pas sur « Mes encadrements »", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), "GET /api/v1/stats/overview": ok({ memories: { total: 0, by_publication_status: [], by_year: [] }, accounts: { total: 0, by_status: [] } }) });
    renderApp("/encadrements");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
  });

  it("le menu affiche le nombre de fiches à vérifier donné par le serveur", async () => {
    fakeServer({
      [ME]: ok(session(staffUser)),
      "GET /api/v1/stats/overview": ok({
        memories: { total: 5, by_publication_status: [{ key: "needs_review", count: 3 }], by_year: [] },
        accounts: { total: 0, by_status: [] },
      }),
    });
    renderApp("/profil");
    expect(await screen.findByRole("button", { name: "3 mémoires à vérifier" })).toBeInTheDocument();
  });
});
