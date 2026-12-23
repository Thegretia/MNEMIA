import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { session, teacherUser } from "../../test/fixtures";
import { fiche, liste, staffUser } from "../../test/gestionFixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok } from "../../test/server";

const TOUTES = "GET /api/v1/memoires?page=1&page_size=20";
const commun = {
  "GET /api/v1/auth/me": ok(session(staffUser)),
  "GET /api/v1/references": ok({ filieres: [], annees: [2025] }),
};

describe("Gestion des mémoires (tâche 14)", () => {
  it("est refusée à un enseignant", async () => {
    fakeServer({ "GET /api/v1/auth/me": ok(session(teacherUser)) });
    renderApp("/memoires");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
  });

  it("donne accès à la revue ou à la modification selon le statut", async () => {
    fakeServer({ ...commun, [TOUTES]: ok(liste([fiche(), fiche({ id: 13, theme: "Autre thème", status: "publie" })])) });
    renderApp("/memoires");
    expect(await screen.findByRole("link", { name: "Vérifier" })).toHaveAttribute("href", "/revue/12");
    expect(screen.getByRole("link", { name: "Modifier" })).toHaveAttribute("href", "/memoires/13/modifier");
  });

  it("filtre la file « À vérifier »", async () => {
    fakeServer({
      ...commun,
      [TOUTES]: ok(liste([fiche(), fiche({ id: 13, theme: "Fiche publiée", status: "publie" })])),
      "GET /api/v1/memoires?statut=a_verifier&page=1&page_size=20": ok(liste([fiche({ theme: "Seule à vérifier" })])),
    });
    renderApp("/memoires");
    await screen.findByText("Fiche publiée");
    await userEvent.click(screen.getByRole("tab", { name: /À vérifier/ }));
    expect(await screen.findByText("Seule à vérifier")).toBeInTheDocument();
    expect(screen.queryByText("Fiche publiée")).not.toBeInTheDocument();
  });

  it("affiche l'erreur puis recharge avec « Réessayer »", async () => {
    let panne = true;
    fakeServer({
      ...commun,
      [TOUTES]: () => (panne ? fail(500, "server_error", "Serveur indisponible.")() : { status: 200, body: liste([fiche()]) }),
    });
    renderApp("/memoires");
    expect(await screen.findByText(/Serveur indisponible/)).toBeInTheDocument();
    panne = false;
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(await screen.findByText("Thème de test")).toBeInTheDocument();
  });
});
