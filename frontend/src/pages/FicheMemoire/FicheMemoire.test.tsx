import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { session, studentUser } from "../../test/fixtures";
import { staffUser } from "../../test/gestionFixtures";
import { renderApp } from "../../test/renderApp";
import { fakeServer, ok, refuse } from "../../test/server";

const ME = "GET /api/v1/auth/me";
const ID = "3f1c2a9e-0000-4000-8000-000000000003";

/** Fiche telle que GET /api/v1/memoires/{id} la renvoie (MemoryItem). */
const memoire = (extra: Record<string, unknown> = {}) => ({
  id: ID, theme: "Thème de test publié", resume: "Résumé de test.", annee: 2026,
  filiere: { code: "SDIA", libelle: "Science des données et IA", affichage: "SDIA" },
  auteurs: ["Auteur Test Gamma"], encadrants: ["Encadrant Test"], status: "publie", acces: "normal",
  embargo_until: null, created_at: "2026-12-01T10:00:00Z", pdf_url: `/api/v1/memoires/${ID}/pdf`, ...extra,
});

/** Réponse à la sonde `Range: bytes=0-0` : nom et taille du PDF. */
const pdf = () => ({
  status: 206,
  headers: { "Content-Range": "bytes 0-0/2726297", "Content-Disposition": 'attachment; filename="memoire-test.pdf"' },
});

describe("Interface 8 · Fiche mémoire", () => {
  it("route absente du serveur : annonce l'indisponibilité", async () => {
    fakeServer({ [ME]: ok(session(studentUser)) });
    renderApp(`/memoires/${ID}`);
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
  });

  it("le lien de retour ramène au catalogue, ou à la recherche par page si l'on en vient", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [`GET /api/v1/memoires/${ID}`]: ok(memoire()), [`GET /api/v1/memoires/${ID}/pdf`]: pdf });
    const vue = renderApp(`/memoires/${ID}`);
    expect(await screen.findByRole("link", { name: /Retour aux résultats/ })).toHaveAttribute("href", "/catalogue");
    vue.unmount();

    fakeServer({ [ME]: ok(session(studentUser)), [`GET /api/v1/memoires/${ID}`]: ok(memoire()), [`GET /api/v1/memoires/${ID}/pdf`]: pdf });
    renderApp({ pathname: `/memoires/${ID}`, state: { retour: "/catalogue?mode=page" } });
    expect(await screen.findByRole("link", { name: /Retour aux résultats/ })).toHaveAttribute("href", "/catalogue?mode=page");
  });

  it("affiche la fiche d'un mémoire librement accessible, avec le lien vers le PDF", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [`GET /api/v1/memoires/${ID}`]: ok(memoire()), [`GET /api/v1/memoires/${ID}/pdf`]: pdf });
    renderApp(`/memoires/${ID}`);
    expect(await screen.findByRole("heading", { name: "Thème de test publié" })).toBeInTheDocument();
    expect(screen.getByText("Auteur Test Gamma")).toBeInTheDocument();
    expect(await screen.findByText("memoire-test.pdf")).toBeInTheDocument();
    expect(screen.getByText(/2,6 Mo/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Lire le PDF/ })).toHaveAttribute("href", `/memoires/${ID}/lecture`);
  });

  it("mémoire sous embargo : la lecture est refusée et la date de levée est indiquée", async () => {
    fakeServer({
      [ME]: ok(session(studentUser)),
      [`GET /api/v1/memoires/${ID}`]: ok(memoire({ acces: "embargo", embargo_until: "2027-06-30" })),
      [`GET /api/v1/memoires/${ID}/pdf`]: refuse(403, "Ce PDF est sous embargo."),
    });
    renderApp(`/memoires/${ID}`);
    expect(await screen.findByText(/Lecture indisponible : ce mémoire est sous embargo/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Lire le PDF/ })).not.toBeInTheDocument();
  });

  it("personnel : lit un mémoire confidentiel quand le serveur l'autorise", async () => {
    fakeServer({
      [ME]: ok(session(staffUser)),
      [`GET /api/v1/memoires/${ID}`]: ok(memoire({ acces: "confidentiel" })),
      [`GET /api/v1/memoires/${ID}/pdf`]: pdf,
    });
    renderApp(`/memoires/${ID}`);
    expect(await screen.findByRole("link", { name: /Lire le PDF/ })).toBeInTheDocument();
  });

  it("embargo expiré : la lecture redevient possible", async () => {
    fakeServer({
      [ME]: ok(session(studentUser)),
      [`GET /api/v1/memoires/${ID}`]: ok(memoire({ acces: "embargo", embargo_until: "2024-01-31" })),
      [`GET /api/v1/memoires/${ID}/pdf`]: pdf,
    });
    renderApp(`/memoires/${ID}`);
    expect(await screen.findByRole("link", { name: /Lire le PDF/ })).toBeInTheDocument();
  });

  it("mémoire sans PDF : le dit, sans afficher « 0 pages »", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [`GET /api/v1/memoires/${ID}`]: ok(memoire({ pdf_url: null })) });
    renderApp(`/memoires/${ID}`);
    expect(await screen.findByText(/Lecture indisponible : aucun PDF n'est disponible/)).toBeInTheDocument();
    expect(screen.queryByText(/0 pages/)).not.toBeInTheDocument();
  });

  it("étudiant : pas de cloche, elle ne concerne que les fiches à vérifier", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [`GET /api/v1/memoires/${ID}`]: ok(memoire()), [`GET /api/v1/memoires/${ID}/pdf`]: pdf });
    renderApp(`/memoires/${ID}`);
    await screen.findByRole("heading", { name: "Thème de test publié" });
    expect(screen.queryByRole("button", { name: "Aucune notification" })).not.toBeInTheDocument();
  });

  it("lecteur : une session expirée ramène à la connexion", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [`GET /api/v1/memoires/${ID}/pdf`]: refuse(401, "Session invalide ou expirée.") });
    renderApp(`/memoires/${ID}/lecture`);
    expect(await screen.findByRole("heading", { name: "Connexion" })).toBeInTheDocument();
  });

  it("mémoire introuvable : affiche le message du serveur", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), "GET /api/v1/memoires/99": refuse(404, "Mémoire introuvable.") });
    renderApp("/memoires/99");
    expect(await screen.findByText("Mémoire introuvable.")).toBeInTheDocument();
  });
});
