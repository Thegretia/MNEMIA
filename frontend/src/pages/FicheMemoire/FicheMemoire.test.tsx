import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { studentUser } from "../../test/fixtures";
import { memoirePublie } from "../../test/memoiresFixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok } from "../../test/server";

const ME = "GET /api/auth/me";
const enableApi = () => vi.stubEnv("VITE_API_ACTIVE", "memoires");

const normal = { ...memoirePublie, id: 3, acces: "normal" as const, embargo_until: null };

describe("Interface 8 · Fiche mémoire", () => {
  it("backend absent : annonce l'indisponibilité sans appeler la fiche", async () => {
    const { calls } = fakeServer({ [ME]: ok(studentUser) });
    renderApp("/memoires/3");
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
    expect(calls.filter((c) => c.path !== "/api/auth/me")).toHaveLength(0);
  });

  it("affiche la fiche d'un mémoire librement accessible, avec le lien vers le PDF", async () => {
    enableApi();
    fakeServer({ [ME]: ok(studentUser), "GET /api/memoires/3": ok(normal) });
    renderApp("/memoires/3");
    expect(await screen.findByRole("heading", { name: "Thème de test publié" })).toBeInTheDocument();
    expect(screen.getByText("Auteur Test Gamma")).toBeInTheDocument();
    expect(screen.getByText("62 pages · 2,6 Mo")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Lire le PDF/ })).toHaveAttribute("href", "/memoires/3/lecture");
  });

  it("mémoire sous embargo : la lecture est refusée et la date de levée est indiquée", async () => {
    enableApi();
    fakeServer({ [ME]: ok(studentUser), "GET /api/memoires/3": ok(memoirePublie) });
    renderApp("/memoires/3");
    expect(await screen.findByText(/Lecture indisponible : ce mémoire est sous embargo/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Lire le PDF/ })).not.toBeInTheDocument();
  });

  it("mémoire introuvable : affiche le message du serveur", async () => {
    enableApi();
    fakeServer({ [ME]: ok(studentUser), "GET /api/memoires/99": fail(404, "not_found", "Mémoire introuvable.") });
    renderApp("/memoires/99");
    expect(await screen.findByText("Mémoire introuvable.")).toBeInTheDocument();
  });
});
