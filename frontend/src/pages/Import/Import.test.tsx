import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { studentUser } from "../../test/fixtures";
import { fichier, lot, staffUser } from "../../test/gestionFixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok } from "../../test/server";

const champFichiers = () => document.querySelector<HTMLInputElement>('input[type="file"]')!;

describe("Import (tâche 13)", () => {
  it("est refusé à un étudiant, sans appeler l'API d'import", async () => {
    const { calls } = fakeServer({ "GET /api/auth/me": ok(studentUser) });
    renderApp("/import");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.startsWith("/api/imports"))).toBe(false);
  });

  it("est ouvert à l'administrateur", async () => {
    fakeServer({ "GET /api/auth/me": ok({ ...staffUser, roles: ["admin"] }), "GET /api/imports/latest": () => ({ status: 200, body: null }) });
    renderApp("/import");
    expect(await screen.findByRole("heading", { name: "Importer des mémoires" })).toBeInTheDocument();
  });

  it("refuse un mauvais format et un fichier vide avec leur motif, sans rien envoyer", async () => {
    const { calls } = fakeServer({ "GET /api/auth/me": ok(staffUser), "GET /api/imports/latest": () => ({ status: 200, body: null }) });
    renderApp("/import");
    await screen.findByRole("heading", { name: "Importer des mémoires" });
    await userEvent.setup({ applyAccept: false }).upload(champFichiers(), [new File(["x"], "notes.docx"), new File([], "vide.pdf")]);
    expect(await screen.findByText(/notes\.docx \(format non autorisé/)).toBeInTheDocument();
    expect(screen.getByText(/vide\.pdf \(fichier vide\)/)).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("propose l'action adaptée au statut et relance un fichier échoué", async () => {
    let relance = false;
    const echoue = fichier({ id: 2, filename: "b.pdf", status: "echoue", memoire_id: null });
    const { calls } = fakeServer({
      "GET /api/auth/me": ok(staffUser),
      "GET /api/imports/latest": () => ({
        status: 200,
        body: lot([fichier(), relance ? fichier({ id: 2, filename: "b.pdf", memoire_id: 13 }) : echoue,
          fichier({ id: 3, filename: "c.png", status: "non_reconnu", memoire_id: null })]),
      }),
      "POST /api/imports/files/2/retry": () => { relance = true; return { status: 200, body: echoue }; },
    });
    renderApp("/import");
    expect(await screen.findByRole("link", { name: "Vérifier" })).toHaveAttribute("href", "/revue/12");
    expect(screen.getByRole("link", { name: "Saisir à la main" })).toHaveAttribute("href", "/revue/nouveau?fichier=3");
    await userEvent.click(screen.getByRole("button", { name: "Relancer" }));
    expect(await screen.findAllByRole("link", { name: "Vérifier" })).toHaveLength(2);
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(1);
  });

  it("ramène à la connexion quand la session a expiré", async () => {
    fakeServer({
      "GET /api/auth/me": ok(staffUser),
      "GET /api/imports/latest": fail(401, "session_expired", "Votre session a expiré."),
    });
    renderApp("/import");
    expect(await screen.findByRole("button", { name: /se connecter/i })).toBeInTheDocument();
    expect(localStorage.getItem("mnemia.token")).toBeNull();
  });
});
