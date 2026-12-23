import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { adminUser, staffUser } from "../../test/backupsFixtures";
import { session, teacherUser } from "../../test/fixtures";
import { catalogue, ficheArchivee, fichePubliee, references } from "../../test/memoiresFixtures";
import { renderApp } from "../../test/renderApp";
import { fakeServer, ok, refuse } from "../../test/server";

const ME = "GET /api/v1/auth/me";
const REFS = "GET /api/v1/references";
const F = "/api/v1/staff/memories";
/** Lecture de la fiche : route publique, ouverte au personnel quel que soit le statut. */
const M = "/api/v1/memoires";

describe("Interface 16 · Modification d'un mémoire", () => {
  it("refuse l'accès à un enseignant (page 403)", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(teacherUser)) });
    renderApp("/memoires/3/modification");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.startsWith(F))).toBe(false);
  });

  it("backend absent : annonce « non disponible côté serveur »", async () => {
    fakeServer({ [ME]: ok(session(staffUser)) });
    renderApp("/memoires/3/modification");
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
  });

  it("fiche publiée : le formulaire est verrouillé (le serveur refuse de la modifier) jusqu'à la dépublication", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${M}/3`]: ok(catalogue(fichePubliee)) });
    renderApp("/memoires/3/modification");
    expect(await screen.findByLabelText("Thème")).toBeDisabled();
    expect(screen.getByText(/dépubliez-la pour modifier/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Enregistrer les modifications" })).not.toBeInTheDocument();
  });

  it("modifie la fiche : Enregistrer reste inactif tant que rien ne change, puis envoie la fiche", async () => {
    const depubliee = { ...fichePubliee, publication_status: "unpublished" as const };
    const { calls } = fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${M}/3`]: ok(catalogue(depubliee)),
      [`PATCH ${F}/3`]: ok({ ...depubliee, theme: "Nouveau thème de test" }),
    });
    renderApp("/memoires/3/modification");
    const theme = await screen.findByLabelText("Thème");
    expect(screen.getByText(/Sous embargo jusqu'au 30\/06\/2999/)).toBeInTheDocument();
    const enregistrer = screen.getByRole("button", { name: "Enregistrer les modifications" });
    expect(enregistrer).toBeDisabled();
    await userEvent.clear(theme);
    await userEvent.type(theme, "Nouveau thème de test");
    await userEvent.click(enregistrer);
    expect(await screen.findByText("Modifications enregistrées.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toMatchObject({ theme: "Nouveau thème de test", program_code: "GL", year: 2025 });
  });

  it("embargo : une date passée est refusée avant tout envoi", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${M}/3`]: ok(catalogue(fichePubliee)) });
    renderApp("/memoires/3/modification");
    const date = await screen.findByLabelText("Jusqu'au");
    await userEvent.clear(date);
    await userEvent.type(date, "2000-01-01");
    await userEvent.click(screen.getByRole("button", { name: "Appliquer" }));
    expect(await screen.findByText("La date de fin d'embargo doit être dans le futur.")).toBeInTheDocument();
    expect(calls.some((c) => c.path.endsWith("/access"))).toBe(false);
  });

  it("archiver après confirmation", async () => {
    let archivee = false;
    const { calls } = fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references),
      [`GET ${M}/3`]: () => ({ status: 200, body: catalogue(archivee ? { ...fichePubliee, publication_status: "archived" } : fichePubliee) }),
      [`POST ${F}/3/archive`]: () => { archivee = true; return { status: 200, body: {} }; },
    });
    renderApp("/memoires/3/modification");
    await userEvent.click(await screen.findByRole("button", { name: /Archiver/ }));
    const dialogue = screen.getByRole("dialog");
    expect(within(dialogue).getByText("Archiver ce mémoire ?")).toBeInTheDocument();
    await userEvent.click(within(dialogue).getByRole("button", { name: "Archiver" }));
    expect(await screen.findByText("Mémoire archivé.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST" && c.path === `${F}/3/archive`)).toBe(true);
    expect(screen.getByLabelText("Thème")).toBeDisabled();
  });

  it("republier : un doublon probable demande une confirmation explicite avant de republier", async () => {
    const depubliee = { ...fichePubliee, publication_status: "unpublished", access_level: "normal", embargo_until: null };
    let confirme = false;
    const { calls } = fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references),
      [`GET ${M}/3`]: () => ({ status: 200, body: catalogue(confirme ? { ...depubliee, publication_status: "published" } : depubliee) }),
      [`POST ${F}/3/review`]: ok({}),
      [`POST ${F}/3/publish`]: (body) => {
        const demande = (body ?? {}) as { confirm_duplicate?: boolean };
        if (demande.confirm_duplicate) { confirme = true; return { status: 200, body: {} }; }
        return { status: 409, body: { detail: { message: "Doublon probable.", duplicates: [{ id: "6" }] } } };
      },
    });
    renderApp("/memoires/3/modification");
    await userEvent.click(await screen.findByRole("button", { name: /Republier/ }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Republier" }));

    const confirmation = await screen.findByRole("dialog");
    expect(within(confirmation).getByText("Republier malgré le doublon probable ?")).toBeInTheDocument();
    expect(calls.filter((c) => c.path === `${F}/3/publish`)).toHaveLength(1);

    await userEvent.click(within(confirmation).getByRole("button", { name: "Republier quand même" }));
    expect(await screen.findByText(/Mémoire republié|republié/i)).toBeInTheDocument();
    const publications = calls.filter((c) => c.path === `${F}/3/publish`);
    expect(publications).toHaveLength(2);
    expect(publications[1].body).toEqual({ confirm_duplicate: true });
  });

  it("mémoire archivé : Restaurer n'est proposé qu'à l'administrateur", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${M}/4`]: ok(catalogue(ficheArchivee)) });
    const vue = renderApp("/memoires/4/modification");
    expect(await screen.findByText(/Seul l'administrateur peut le restaurer/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Restaurer/ })).not.toBeInTheDocument();
    vue.unmount();

    fakeServer({ [ME]: ok(session(adminUser)), [REFS]: ok(references), [`GET ${M}/4`]: ok(catalogue(ficheArchivee)) });
    renderApp("/memoires/4/modification");
    expect(await screen.findByRole("button", { name: /Restaurer/ })).toBeInTheDocument();
  });

  it("remplacer le PDF : refuse un autre format sans requête", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${M}/3`]: ok(catalogue(fichePubliee)) });
    renderApp("/memoires/3/modification");
    await screen.findByText(/Aucun PDF disponible/);
    await userEvent.upload(screen.getByTestId("modif-pdf"), new File(["x"], "notes.docx"), { applyAccept: false });
    expect(await screen.findByText("Le fichier doit être un PDF.")).toBeInTheDocument();
    expect(calls.some((c) => c.method !== "GET")).toBe(false);
  });

  it("transition refusée par le serveur : message affiché", async () => {
    fakeServer({
      [ME]: ok(session(staffUser)), [REFS]: ok(references), [`GET ${M}/3`]: ok(catalogue(fichePubliee)),
      [`POST ${F}/3/unpublish`]: refuse(409, "Seule une fiche publiée peut être dépubliée."),
    });
    renderApp("/memoires/3/modification");
    await userEvent.click(await screen.findByRole("button", { name: /Dépublier/ }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dépublier" }));
    expect(await screen.findByText("Seule une fiche publiée peut être dépubliée.")).toBeInTheDocument();
  });
});
