import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { session, studentUser } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fail, fakeServer, ok } from "../test/server";

const ME = "GET /api/v1/auth/me";
const CHERCHER = "GET /api/v1/memoires?page_size=100";
const POSER = "POST /api/v1/memoires/m1/chat/messages";
const memoire = {
  id: "m1", theme: "Détection de fraude", resume: null, annee: 2026, filiere: null, auteurs: ["A"], encadrants: [],
  status: "publie", acces: "normal", embargo_until: null, created_at: "2026-12-01T10:00:00Z", pdf_url: null,
};

describe("Assistant IA", () => {
  it("exige un mémoire, puis envoie la question au service et garde la conversation", async () => {
    document.cookie = "mnemia_csrf=test; path=/";
    const reponses = [
      { session_id: "s1", answer: "Réponse 1", sources: [{ passage_id: "p", page_number: 4, excerpt: "x", similarity: 0.9 }] },
      { session_id: "s1", answer: "Réponse 2", sources: [] },
    ];
    const { calls } = fakeServer({
      [ME]: ok(session(studentUser)),
      [CHERCHER]: ok({ items: [memoire], total: 1 }),
      [POSER]: () => ({ status: 200, body: reponses.shift() }),
    });
    renderApp("/assistant");
    const zone = await screen.findByLabelText("Votre message à l’assistant IA");
    await userEvent.type(zone, "Bonjour");
    await userEvent.click(screen.getByRole("button", { name: /Envoyer/ }));
    expect(await screen.findByText(/Choisissez d’abord le mémoire/)).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);

    await userEvent.click(await screen.findByRole("button", { name: /Détection de fraude/ }));
    await userEvent.click(screen.getByRole("button", { name: /Envoyer/ }));
    expect(await screen.findByText("Réponse 1")).toBeInTheDocument();
    expect(screen.getByText("Sources : page 4")).toBeInTheDocument();

    await userEvent.type(zone, "Et ensuite ?");
    await userEvent.click(screen.getByRole("button", { name: /Envoyer/ }));
    expect(await screen.findByText("Réponse 2")).toBeInTheDocument();
    const envois = calls.filter((c) => c.method === "POST").map((c) => c.body);
    expect(envois).toEqual([
      { question: "Bonjour", session_id: null },
      { question: "Et ensuite ?", session_id: "s1" },
    ]);
  });

  it("affiche le refus du service sans perdre la page", async () => {
    document.cookie = "mnemia_csrf=test; path=/";
    fakeServer({
      [ME]: ok(session(studentUser)),
      [CHERCHER]: ok({ items: [memoire], total: 1 }),
      [POSER]: fail(409, "not_indexed", "Ce mémoire n’est pas encore indexé."),
    });
    renderApp("/assistant");
    await userEvent.click(await screen.findByRole("button", { name: /Détection de fraude/ }));
    await userEvent.type(screen.getByLabelText("Votre message à l’assistant IA"), "Résumé ?");
    await userEvent.click(screen.getByRole("button", { name: /Envoyer/ }));
    await waitFor(() => expect(screen.getByText("Ce mémoire n’est pas encore indexé.")).toBeInTheDocument());
  });
});
