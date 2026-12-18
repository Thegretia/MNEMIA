import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { studentUser, teacherUser } from "../test/fixtures";
import { theses } from "../test/supervisionsFixtures";
import { renderApp } from "../test/renderApp";
import { fail, fakeServer, ok } from "../test/server";

const ME = "GET /api/auth/me";
const LIST = "GET /api/enseignants/me/encadrements";
const enableBackend = () => vi.stubEnv("VITE_API_ACTIVE", "supervisions");

function captureCsv() {
  const blobs: Blob[] = [];
  vi.stubGlobal("URL", Object.assign(URL, {
    createObjectURL: (b: Blob) => { blobs.push(b); return "blob:test"; },
    revokeObjectURL: () => {},
  }));
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  return blobs;
}

describe("Interface 12 : Mes encadrements", () => {
  it("refuse l'accès à un compte sans rôle enseignant (403) et masque l'entrée de navigation", async () => {
    const { calls } = fakeServer({ [ME]: ok(studentUser) });
    renderApp("/encadrements");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Navigation principale" });
    expect(within(nav).queryByText("Encadrements")).not.toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("encadrements"))).toBe(false);
  });

  it("sans route serveur : état « non disponible », export désactivé, aucune requête", async () => {
    const { calls } = fakeServer({ [ME]: ok(teacherUser) });
    renderApp("/encadrements");
    expect(await screen.findByRole("heading", { name: "Fonction non disponible côté serveur" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Exporter \(CSV\)/ })).toBeDisabled();
    expect(calls.some((c) => c.path.includes("encadrements"))).toBe(false);
  });

  it("liste vide : message dédié, export désactivé", async () => {
    enableBackend();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: ok({ items: [] }) });
    renderApp("/encadrements");
    expect(await screen.findByRole("heading", { name: "Aucun encadrement pour le moment" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Exporter \(CSV\)/ })).toBeDisabled();
  });

  it("regroupe par année (récente d'abord) avec des compteurs cohérents", async () => {
    enableBackend();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: ok({ items: theses }) });
    renderApp("/encadrements");
    await screen.findByText(theses[0].theme);
    const headings = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(headings).toEqual(["20262 mémoires", "20241 mémoire", "Année non renseignée1 mémoire"]);
    const chips = within(screen.getByRole("group", { name: "Filtrer par année" })).getAllByRole("button").map((b) => b.textContent);
    expect(chips).toEqual(["Toutes", "2026", "2024", "Année non renseignée"]);
    expect(screen.getByText((_, el) => el?.classList.contains("thesis__meta") === true && el.textContent === "Auteur Test Deux, Auteur Test Trois · FIL2")).toBeInTheDocument();
    expect(screen.getByText("Auteur non renseigné")).toBeInTheDocument();
  });

  it("filtre par année : seuls les mémoires de l'année choisie restent", async () => {
    enableBackend();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: ok({ items: theses }) });
    renderApp("/encadrements");
    await screen.findByText(theses[0].theme);
    await userEvent.click(screen.getByRole("button", { name: "2024" }));
    expect(screen.getByRole("button", { name: "2024" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(theses[2].theme)).toBeInTheDocument();
    expect(screen.queryByText(theses[0].theme)).not.toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["20241 mémoire"]);
    await userEvent.click(screen.getByRole("button", { name: "Toutes" }));
    expect(screen.getAllByRole("link", { name: /Thème de test/ })).toHaveLength(4);
  });

  it("chaque carte ouvre la fiche du mémoire", async () => {
    enableBackend();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: ok({ items: theses }) });
    renderApp("/encadrements");
    const link = await screen.findByRole("link", { name: new RegExp(theses[2].theme.replace(/[()]/g, "\\$&")) });
    expect(link).toHaveAttribute("href", "/memoires/13");
    await userEvent.click(link);
    expect(await screen.findByRole("heading", { name: "Fiche mémoire", level: 2 })).toBeInTheDocument();
  });

  it("export CSV : exactement la liste affichée, avec le filtre annuel", async () => {
    enableBackend();
    const blobs = captureCsv();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: ok({ items: theses }) });
    renderApp("/encadrements");
    await screen.findByText(theses[0].theme);
    await userEvent.click(screen.getByRole("button", { name: "2026" }));
    await userEvent.click(screen.getByRole("button", { name: /Exporter \(CSV\)/ }));
    expect(blobs).toHaveLength(1);
    const text = await blobs[0].text();
    const lines = text.replace(/^﻿/, "").trim().split("\r\n");
    expect(lines[0]).toBe("Année;Thème;Auteur(s);Filière");
    expect(lines).toHaveLength(3);
    expect(text).toContain(theses[0].theme);
    expect(text).toContain("Auteur Test Deux, Auteur Test Trois");
    expect(text).not.toContain(theses[2].theme);
    expect(text).not.toContain(theses[3].theme);
  });

  it("erreur API : message et bouton Réessayer, aucune carte affichée", async () => {
    enableBackend();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: fail(500, "server_error", "Une erreur est survenue. Réessayez dans un instant.") });
    renderApp("/encadrements");
    expect(await screen.findByRole("alert")).toHaveTextContent("Une erreur est survenue");
    expect(screen.getByRole("button", { name: "Réessayer" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Thème/ })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Exporter \(CSV\)/ })).toBeDisabled();
  });

  it("refus du serveur (403) même si l'interface laisse passer : message affiché, aucune donnée", async () => {
    enableBackend();
    fakeServer({ [ME]: ok(teacherUser), [LIST]: fail(403, "forbidden", "Votre compte n'a pas les droits pour accéder à cette page.") });
    renderApp("/encadrements");
    expect(await screen.findByRole("alert")).toHaveTextContent("n'a pas les droits");
    expect(screen.queryByRole("link", { name: /Thème/ })).not.toBeInTheDocument();
  });
});
