import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { adminUser, staffUser } from "../../test/backupsFixtures";
import { studentUser } from "../../test/fixtures";
import { references, revueDoublon, revueNonReconnue } from "../../test/memoiresFixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok } from "../../test/server";

const ME = "GET /api/auth/me";
const REFS = "GET /api/references";
const enableApi = () => vi.stubEnv("VITE_API_ACTIVE", "memoires");

describe("Interface 15 · Revue de fiche", () => {
  it("refuse l'accès à un étudiant (page 403), sans appeler les routes des mémoires", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(studentUser) });
    renderApp("/revue/1");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.startsWith("/api/memoires"))).toBe(false);
  });

  it("backend absent : annonce « non disponible côté serveur » et n'envoie aucune requête", async () => {
    const { calls } = fakeServer({ [ME]: ok(staffUser) });
    renderApp("/revue/1");
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
    expect(calls.filter((c) => c.path !== "/api/auth/me")).toHaveLength(0);
  });

  it("affiche la fiche proposée : pastilles d'état, confiance, doublon et explications", async () => {
    enableApi();
    fakeServer({ [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/1/revue": ok(revueDoublon) });
    renderApp("/revue/1");
    expect(await screen.findByDisplayValue("Thème de test détecté")).toBeInTheDocument();
    expect(screen.getByText("0,78")).toBeInTheDocument();
    expect(screen.getByText(/Doublon probable/)).toBeInTheDocument();
    expect(screen.getByText(/vérifiez l'orthographe du nom/)).toBeInTheDocument();
    expect(screen.getByText(/Aucune section « Résumé »/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Page de garde du mémoire" })).toBeInTheDocument();
  });

  it("un champ modifié passe à « Corrigé » et chaque personne est saisie séparément", async () => {
    enableApi();
    fakeServer({ [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/1/revue": ok(revueDoublon) });
    renderApp("/revue/1");
    const saisie = await screen.findByLabelText("Encadrants");
    await userEvent.click(screen.getByRole("button", { name: "Encadrant Test Btea" }));
    expect(saisie).toHaveValue("Encadrant Test Btea");
    await userEvent.clear(saisie);
    await userEvent.type(saisie, "Encadrant Test Beta{Enter}Second Encadrant{Enter}");
    expect(screen.getByRole("button", { name: "Retirer Encadrant Test Beta" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retirer Second Encadrant" })).toBeInTheDocument();
    const champ = saisie.closest("div[class*='champ']") as HTMLElement;
    expect(within(champ).getByText("Corrigé")).toBeInTheDocument();
  });

  it("publier une fiche incomplète : erreurs sous les champs, aucune requête de publication", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/2/revue": ok(revueNonReconnue) });
    renderApp("/revue/2");
    expect(await screen.findByText(/lecture automatique n'a pas abouti/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Publier la fiche/ }));
    expect(screen.getByText("Saisissez le thème du mémoire.")).toBeInTheDocument();
    expect(screen.getByText("Ajoutez au moins un auteur.")).toBeInTheDocument();
    expect(screen.getByText("Choisissez une filière.")).toBeInTheDocument();
    expect(calls.some((c) => c.path.endsWith("/publier"))).toBe(false);
  });

  it("doublon probable : demande une confirmation, puis publie avec confirmer_doublon", async () => {
    enableApi();
    const { calls } = fakeServer({
      [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/1/revue": ok(revueDoublon),
      "POST /api/memoires/1/publier": ok({ id: 1, theme: "Thème de test détecté" }),
    });
    renderApp("/revue/1");
    await userEvent.selectOptions(await screen.findByLabelText("Filière"), "SDIA");
    await userEvent.click(screen.getByRole("button", { name: /Publier la fiche/ }));
    expect(await screen.findByText("Publier malgré le doublon probable ?")).toBeInTheDocument();
    expect(calls.some((c) => c.path.endsWith("/publier"))).toBe(false);
    await userEvent.click(screen.getByRole("button", { name: /Publier quand même/ }));
    expect(await screen.findByText(/est maintenant visible dans le catalogue/)).toBeInTheDocument();
    const envoi = calls.find((c) => c.path === "/api/memoires/1/publier");
    expect(envoi?.body).toMatchObject({ confirmer_doublon: true, fiche: { filiere: "SDIA", annee: 2026, corriges: ["filiere"] } });
  });

  it("refuser avec un motif", async () => {
    enableApi();
    const { calls } = fakeServer({
      [ME]: ok(adminUser), [REFS]: ok(references), "GET /api/memoires/1/revue": ok(revueDoublon),
      "POST /api/memoires/1/refuser": ok(),
    });
    renderApp("/revue/1");
    await userEvent.click(await screen.findByRole("button", { name: /^Refuser$/ }));
    await userEvent.type(screen.getByLabelText("Motif (facultatif)"), "Hors périmètre");
    await userEvent.click(screen.getByRole("button", { name: "Refuser la fiche" }));
    expect(await screen.findByText(/a quitté la file de revue/)).toBeInTheDocument();
    expect(calls.find((c) => c.path === "/api/memoires/1/refuser")?.body).toEqual({ motif: "Hors périmètre" });
  });

  it("affiche l'erreur du serveur, et « introuvable » pour un 404", async () => {
    enableApi();
    fakeServer({
      [ME]: ok(staffUser), [REFS]: ok(references),
      "GET /api/memoires/9/revue": fail(404, "not_found", "Ce mémoire n'existe pas ou a été supprimé."),
    });
    renderApp("/revue/9");
    expect(await screen.findByRole("heading", { name: "Fiche introuvable" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText("Ce mémoire n'existe pas ou a été supprimé.")).toBeInTheDocument());
  });
});
