import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { session, studentUser } from "../../test/fixtures";
import { renderApp } from "../../test/renderApp";
import { fakeServer, ok, refuse } from "../../test/server";

const ME = "GET /api/v1/auth/me";
const RECHERCHE = "POST /api/v1/recherche/page";
const page = () => new File(["png"], "page_de_garde.png", { type: "image/png" });

/** Fiches lues ensuite via GET /api/v1/memoires/{id} (MemoryItem). */
const item = (id: string, theme: string, auteur: string, annee: number, extra: Record<string, unknown> = {}) => ({
  id, theme, resume: "", annee, filiere: null, auteurs: [auteur], encadrants: [], status: "publie", acces: "normal",
  embargo_until: null, created_at: "2026-12-01T10:00:00Z", pdf_url: `/api/v1/memoires/${id}/pdf`, ...extra,
});
const trouve = item("3", "Thème trouvé", "Auteur Trouvé", 2026, {
  encadrants: ["Encadrant Trouvé"], filiere: { code: "SDIA", libelle: "Science des données et IA", affichage: "SDIA" },
});
const proche = item("7", "Travail voisin", "Auteur Voisin", 2024);
const resultats = (...liste: { id: string; theme: string; annee: number }[]) => ({
  fiche_lue: {}, message: null, resultats: liste.map((m, i) => ({ id: m.id, theme: m.theme, annee: m.annee, score: 0.9 - i / 10 })),
});

async function deposer() {
  const entree = await screen.findByLabelText("Choisir une page");
  await userEvent.upload(entree, page());
}

beforeAll(() => {
  URL.createObjectURL = vi.fn(() => "blob:test");
  URL.revokeObjectURL = vi.fn();
});

describe("Interface 7 · Recherche par page", () => {
  it("route absente du serveur : annonce l'indisponibilité", async () => {
    fakeServer({ [ME]: ok(session(studentUser)) });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
  });

  it("affiche le mémoire correspondant, puis les travaux proches", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [RECHERCHE]: ok(resultats(trouve, proche)), "GET /api/v1/memoires/3": ok(trouve), "GET /api/v1/memoires/7": ok(proche) });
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
    fakeServer({ [ME]: ok(session(studentUser)), [RECHERCHE]: ok(resultats()) });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText("Aucun mémoire trouvé.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Rechercher par mots/ })).toBeInTheDocument();
  });

  it("page illisible : demande une meilleure image", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [RECHERCHE]: refuse(422, "Page illisible : reprends une image plus nette.") });
    renderApp("/recherche-par-page");
    await deposer();
    expect(await screen.findByText(/Reprenez la photo avec plus de lumière/)).toBeInTheDocument();
  });
});
