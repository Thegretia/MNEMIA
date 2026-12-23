import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { session, studentUser } from "../../test/fixtures";
import { renderApp } from "../../test/renderApp";
import { fakeServer, ok, refuse } from "../../test/server";

const ME = "GET /api/v1/auth/me";
const REFS = "GET /api/v1/references";
const recherche = (criteres: Record<string, string> = {}) => `GET /api/v1/memoires?${new URLSearchParams({ ...criteres, page_size: "100" })}`;

/** Élément de GET /api/v1/memoires, au format du serveur. */
const item = (id: string, theme: string, extra: Record<string, unknown> = {}) => ({
  id, theme, resume: `Résumé de ${theme}.`, annee: 2025,
  filiere: { code: "SDIA", libelle: "Science des données et IA", affichage: "Science des données et IA" },
  auteurs: ["Auteur Test"], encadrants: ["Encadrant Test"], status: "publie", acces: "normal",
  embargo_until: null, created_at: "2026-12-01T10:00:00Z", pdf_url: `/api/v1/memoires/${id}/pdf`, ...extra,
});
const page = (items: unknown[], total = items.length) => ({ items, total, page: 1, page_size: 100, interpretation: {} });
const references = { filieres: [{ code: "SDIA", libelle: "Science des données et IA", affichage: "Science des données et IA" }, { code: "GL", libelle: "Génie logiciel", affichage: "Génie logiciel" }], annees: [2026, 2025] };

describe("Catalogue : branché sur le serveur", () => {
  it("affiche les mémoires renvoyés par le serveur, avec un lien vers chaque fiche", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [REFS]: ok(references), [recherche()]: ok(page([item("m-1", "Premier thème de test"), item("m-2", "Second thème de test", { annee: null, auteurs: [] })])) });
    renderApp("/catalogue");
    expect(await screen.findByRole("link", { name: "Premier thème de test" })).toHaveAttribute("href", "/memoires/m-1");
    expect(screen.getByRole("link", { name: "Second thème de test" })).toBeInTheDocument();
    expect(screen.getByText("Année inconnue")).toBeInTheDocument();
    expect(screen.queryByText(/fictifs/)).not.toBeInTheDocument();
  });

  it("propose les filtres du serveur et les envoie avec la recherche", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(studentUser)), [REFS]: ok(references), [recherche()]: ok(page([item("m-1", "Premier thème de test")])),
      [recherche({ annee: "2026", filiere: "GL" })]: ok(page([item("m-3", "Thème de génie logiciel", { annee: 2026 })])),
    });
    renderApp("/catalogue");
    await screen.findByRole("link", { name: "Premier thème de test" });
    await userEvent.selectOptions(screen.getByLabelText("Année"), "2026");
    await userEvent.selectOptions(screen.getByLabelText("Filière"), "GL");
    expect(await screen.findByRole("link", { name: "Thème de génie logiciel" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Premier thème de test" })).not.toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("annee=2026") && c.path.includes("filiere=GL"))).toBe(true);
  });

  it("recherche par mots : interroge le serveur après la saisie", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(studentUser)), [REFS]: ok(references), [recherche()]: ok(page([item("m-1", "Premier thème de test")])),
      [recherche({ q: "réseau" })]: ok(page([item("m-4", "Optimisation du réseau")])),
    });
    renderApp("/catalogue");
    await screen.findByRole("link", { name: "Premier thème de test" });
    await userEvent.type(screen.getByRole("searchbox"), "réseau");
    expect(await screen.findByRole("link", { name: "Optimisation du réseau" }, { timeout: 4000 })).toBeInTheDocument();
    expect(calls.filter((c) => c.path.includes("q="))).toHaveLength(1);
  });

  it("aucun résultat : message adapté et bouton pour effacer les filtres", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [REFS]: ok(references), [recherche()]: ok(page([item("m-1", "Premier thème de test")])), [recherche({ annee: "2026" })]: ok(page([])) });
    renderApp("/catalogue");
    await screen.findByRole("link", { name: "Premier thème de test" });
    await userEvent.selectOptions(screen.getByLabelText("Année"), "2026");
    expect(await screen.findByText("Aucun résultat pour ces critères")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Effacer les filtres" }));
    expect(await screen.findByRole("link", { name: "Premier thème de test" })).toBeInTheDocument();
  });

  it("catalogue vide : le dit simplement", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [REFS]: ok({ filieres: [], annees: [] }), [recherche()]: ok(page([])) });
    renderApp("/catalogue");
    expect(await screen.findByText("Aucun mémoire publié pour le moment.")).toBeInTheDocument();
  });

  it("indique quand tous les résultats ne sont pas affichés", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [REFS]: ok(references), [recherche()]: ok(page([item("m-1", "Premier thème de test")], 250)) });
    renderApp("/catalogue");
    expect(await screen.findByText(/sur 250/)).toBeInTheDocument();
  });

  it("erreur du serveur : message clair, pas de faux résultats", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [REFS]: ok(references), [recherche()]: refuse(500, "Erreur interne.") });
    renderApp("/catalogue");
    expect(await screen.findByRole("alert")).toHaveTextContent("Catalogue indisponible");
    expect(screen.queryByRole("link", { name: /Consulter la fiche/ })).not.toBeInTheDocument();
  });
});
