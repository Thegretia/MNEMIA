import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { studentUser } from "../../test/fixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok } from "../../test/server";

const ME = "GET /api/auth/me";
const RECHERCHE = "POST /api/memoires/recherche-page";
const enableApi = () => vi.stubEnv("VITE_API_ACTIVE", "memoires");
const page = () => new File(["png"], "page_de_garde.png", { type: "image/png" });

const trouve = {
  id: 3, theme: "Thème trouvé", auteurs: ["Auteur Trouvé"], encadrants: ["Encadrant Trouvé"],
  annee: 2026, filiere: { code: "SDIA", libelle: "Science des données et IA", affichage: "SDIA" }, resume: "",
};
const proche = { id: 7, theme: "Travail voisin", auteurs: ["Auteur Voisin"], encadrants: [], annee: 2024, filiere: null, resume: "" };

async function deposer() {
  const entree = await screen.findByLabelText("Choisir une page");
  await userEvent.upload(entree, page());
}

beforeAll(() => {
  URL.createObjectURL = vi.fn(() => "blob:test");
  URL.revokeObjectURL = vi.fn();
});

describe("Interface 7 · Recherche par page", () => {
  it("backend absent : annonce l'indisponibilité sans lancer de recherche", async () => {
    const { calls } = fakeServer({ [ME]: ok(studentUser) });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
    expect(calls.filter((c) => c.path !== "/api/auth/me")).toHaveLength(0);
  });

  it("affiche le mémoire correspondant, puis les travaux proches", async () => {
    enableApi();
    fakeServer({ [ME]: ok(studentUser), [RECHERCHE]: ok({ memoire: trouve, travaux_proches: [proche] }) });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText("Mémoire correspondant")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Thème trouvé" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Travaux proches" })).toBeInTheDocument();
    expect(screen.getByText("Travail voisin")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Lire le PDF" })).toHaveAttribute("href", "/memoires/3/lecture");
    expect(screen.getByText(/n'est pas ajouté au catalogue/)).toBeInTheDocument();
  });

  it("aucun mémoire trouvé : propose la recherche par mots", async () => {
    enableApi();
    fakeServer({ [ME]: ok(studentUser), [RECHERCHE]: ok({ memoire: null, travaux_proches: [] }) });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText("Aucun mémoire trouvé.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Rechercher par mots/ })).toBeInTheDocument();
  });

  it("page illisible : demande une meilleure image", async () => {
    enableApi();
    fakeServer({ [ME]: ok(studentUser), [RECHERCHE]: fail(422, "page_illisible", "Page illisible.") });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText(/Reprenez la photo avec plus de lumière/)).toBeInTheDocument();
  });
});
