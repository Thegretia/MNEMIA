import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { adminUser, corruptBackup, failedBackup, okBackup, runningBackup, staffUser } from "../test/backupsFixtures";
import { session } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fail, fakeServer, ok } from "../test/server";

const ME = "GET /api/v1/auth/me";
const LIST = "GET /api/v1/admin/backups";
const CREATE = "POST /api/v1/admin/backups";
const RESTORE = "POST /api/v1/admin/restore";

const enableApi = () => vi.stubEnv("VITE_API_ACTIVE", "backups");

describe("Interface 21 · Sauvegardes et restauration", () => {
  it("refuse l'accès à un compte non administrateur (page 403), sans appeler les routes de sauvegarde", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(session(staffUser)) });
    renderApp("/sauvegardes");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(screen.getByText(/réservée à l'administrateur/)).toBeInTheDocument();
    expect(calls.some((c) => c.path.startsWith("/api/v1/admin"))).toBe(false);
  });

  it("backend absent : affiche « non disponible côté serveur », désactive les boutons et n'envoie aucune requête", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(adminUser)) });
    renderApp("/sauvegardes");
    expect(await screen.findByRole("heading", { name: "Sauvegardes et restauration" })).toBeInTheDocument();
    expect(screen.getByText(/pas encore disponibles côté serveur/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Lancer une sauvegarde/ })).toBeDisabled();
    expect(calls.filter((c) => c.path.startsWith("/api/v1/admin"))).toHaveLength(0);
  });

  it("route activée mais absente (404) : bascule sur l'état « non disponible », jamais un faux succès", async () => {
    enableApi();
    fakeServer({ [ME]: ok(session(adminUser)) });
    renderApp("/sauvegardes");
    expect(await screen.findByText(/pas encore disponibles côté serveur/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Lancer une sauvegarde/ })).toBeDisabled();
  });

  it("affiche la liste, la plus récente d'abord, avec état, contenu, taille et intégrité", async () => {
    enableApi();
    fakeServer({ [ME]: ok(session(adminUser)), [LIST]: ok({ items: [corruptBackup, okBackup, failedBackup] }) });
    renderApp("/sauvegardes");
    const items = await screen.findAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(within(items[0]).getByText("Échouée")).toBeInTheDocument();
    expect(within(items[0]).getByText("Espace disque insuffisant.")).toBeInTheDocument();
    expect(within(items[0]).getByRole("button", { name: /Restaurer/ })).toBeDisabled();
    expect(within(items[1]).getByText("Terminée")).toBeInTheDocument();
    expect(within(items[1]).getByText(/base de données \+ fichiers · 1,5 Go · 128 fichiers/)).toBeInTheDocument();
    expect(within(items[1]).getByText("Intégrité vérifiée (SHA-256)")).toBeInTheDocument();
    expect(within(items[1]).getByRole("button", { name: /Restaurer/ })).toBeEnabled();
    expect(within(items[2]).getByRole("button", { name: /Restaurer/ })).toBeDisabled();
    expect(within(items[2]).getByText(/empreinte incorrecte/)).toBeInTheDocument();
  });

  it("liste vide et erreur de chargement avec bouton Réessayer", async () => {
    enableApi();
    let n = 0;
    fakeServer({
      [ME]: ok(session(adminUser)),
      [LIST]: () => (n++ === 0 ? { status: 500, body: { detail: { code: "server_error", message: "Le serveur ne répond pas." } } } : { status: 200, body: { items: [] } }),
    });
    renderApp("/sauvegardes");
    expect(await screen.findByText("Le serveur ne répond pas.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Réessayer/ }));
    expect(await screen.findByText(/Aucune sauvegarde pour le moment/)).toBeInTheDocument();
  });

  it("lance une sauvegarde de la base ET des fichiers, puis recharge la liste", async () => {
    enableApi();
    let created = false;
    const { calls } = fakeServer({
      [ME]: ok(session(adminUser)),
      [LIST]: () => ({ status: 200, body: { items: created ? [runningBackup, okBackup] : [okBackup] } }),
      [CREATE]: () => { created = true; return { status: 202, body: runningBackup }; },
    });
    renderApp("/sauvegardes");
    await screen.findAllByRole("listitem");
    await userEvent.click(screen.getByRole("button", { name: /Lancer une sauvegarde/ }));
    expect(await screen.findByText(/Sauvegarde lancée/)).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST" && c.path === "/api/v1/admin/backups")?.body).toEqual({ include_database: true, include_files: true });
    expect(await screen.findByText("En cours")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Lancer une sauvegarde/ })).toBeDisabled();
  });

  it("affiche le message du serveur si une sauvegarde est refusée (409)", async () => {
    enableApi();
    fakeServer({
      [ME]: ok(session(adminUser)), [LIST]: ok({ items: [okBackup] }),
      [CREATE]: fail(409, "backup_in_progress", "Une sauvegarde est déjà en cours."),
    });
    renderApp("/sauvegardes");
    await screen.findAllByRole("listitem");
    await userEvent.click(screen.getByRole("button", { name: /Lancer une sauvegarde/ }));
    expect(await screen.findByText("Une sauvegarde est déjà en cours.")).toBeInTheDocument();
  });

  it("restauration : confirmation obligatoire (case + mot RESTAURER) avant tout appel", async () => {
    enableApi();
    const { calls } = fakeServer({
      [ME]: ok(session(adminUser)), [LIST]: ok({ items: [okBackup] }),
      [RESTORE]: ok({ status: "en_cours", message: "Restauration lancée. La plateforme sera indisponible quelques minutes." }),
    });
    renderApp("/sauvegardes");
    const [item] = await screen.findAllByRole("listitem");
    await userEvent.click(within(item).getByRole("button", { name: /Restaurer/ }));

    const dialog = screen.getByRole("alertdialog", { name: /Restaurer cette sauvegarde/ });
    expect(within(dialog).getByText(/Action irréversible/)).toBeInTheDocument();
    const confirm = within(dialog).getByRole("button", { name: /Confirmer la restauration/ });
    expect(confirm).toBeDisabled();

    await userEvent.click(within(dialog).getByRole("checkbox"));
    expect(confirm).toBeDisabled();
    await userEvent.type(within(dialog).getByLabelText(/Pour confirmer/), "restaurer");
    expect(confirm).toBeDisabled(); // la casse compte
    await userEvent.clear(within(dialog).getByLabelText(/Pour confirmer/));
    await userEvent.type(within(dialog).getByLabelText(/Pour confirmer/), "RESTAURER");
    expect(calls.some((c) => c.path === "/api/v1/admin/restore")).toBe(false);

    await userEvent.click(confirm);
    expect(await screen.findByText(/Restauration lancée/)).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(calls.find((c) => c.path === "/api/v1/admin/restore")?.body).toEqual({ backup_id: "bk-test-1", confirmation: "RESTAURER" });
  });

  it("restauration annulée (bouton ou Échap) : aucun appel au serveur", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(session(adminUser)), [LIST]: ok({ items: [okBackup] }) });
    renderApp("/sauvegardes");
    const [item] = await screen.findAllByRole("listitem");
    await userEvent.click(within(item).getByRole("button", { name: /Restaurer/ }));
    await userEvent.click(screen.getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    await userEvent.click(within(item).getByRole("button", { name: /Restaurer/ }));
    await userEvent.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(calls.some((c) => c.path === "/api/v1/admin/restore")).toBe(false);
  });

  it("restauration refusée par le serveur : la fenêtre reste ouverte avec le message", async () => {
    enableApi();
    fakeServer({
      [ME]: ok(session(adminUser)), [LIST]: ok({ items: [okBackup] }),
      [RESTORE]: fail(409, "backup_invalid", "Empreinte SHA-256 incorrecte : restauration annulée."),
    });
    renderApp("/sauvegardes");
    const [item] = await screen.findAllByRole("listitem");
    await userEvent.click(within(item).getByRole("button", { name: /Restaurer/ }));
    const dialog = screen.getByRole("alertdialog");
    await userEvent.click(within(dialog).getByRole("checkbox"));
    await userEvent.type(within(dialog).getByLabelText(/Pour confirmer/), "RESTAURER");
    await userEvent.click(within(dialog).getByRole("button", { name: /Confirmer la restauration/ }));
    expect(await within(dialog).findByText(/restauration annulée/)).toBeInTheDocument();
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });
});
