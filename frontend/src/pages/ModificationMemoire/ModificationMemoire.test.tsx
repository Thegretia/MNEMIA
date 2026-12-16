import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { adminUser, staffUser } from "../../test/backupsFixtures";
import { teacherUser } from "../../test/fixtures";
import { memoireArchive, memoirePublie, references } from "../../test/memoiresFixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok } from "../../test/server";

const ME = "GET /api/auth/me";
const REFS = "GET /api/references";
const enableApi = () => vi.stubEnv("VITE_API_ACTIVE", "memoires");

describe("Interface 16 · Modification d'un mémoire", () => {
  it("refuse l'accès à un enseignant (page 403)", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(teacherUser) });
    renderApp("/memoires/3/modification");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.startsWith("/api/memoires"))).toBe(false);
  });

  it("backend absent : annonce « non disponible côté serveur » et n'envoie aucune requête", async () => {
    const { calls } = fakeServer({ [ME]: ok(staffUser) });
    renderApp("/memoires/3/modification");
    expect(await screen.findByText(/pas encore disponible côté serveur/)).toBeInTheDocument();
    expect(calls.filter((c) => c.path !== "/api/auth/me")).toHaveLength(0);
  });

  it("modifie la fiche : Enregistrer reste inactif tant que rien ne change, puis envoie la fiche", async () => {
    enableApi();
    const { calls } = fakeServer({
      [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/3": ok(memoirePublie),
      "PATCH /api/memoires/3": ok({ ...memoirePublie, theme: "Nouveau thème de test" }),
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
    expect(calls.find((c) => c.method === "PATCH")?.body).toMatchObject({ theme: "Nouveau thème de test", filiere: "GL", annee: 2025 });
  });

  it("embargo : une date passée est refusée avant tout envoi", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/3": ok(memoirePublie) });
    renderApp("/memoires/3/modification");
    const date = await screen.findByLabelText("Jusqu'au");
    await userEvent.clear(date);
    await userEvent.type(date, "2000-01-01");
    await userEvent.click(screen.getByRole("button", { name: "Appliquer" }));
    expect(await screen.findByText("La date de fin d'embargo doit être dans le futur.")).toBeInTheDocument();
    expect(calls.some((c) => c.path.endsWith("/acces"))).toBe(false);
  });

  it("archiver après confirmation", async () => {
    enableApi();
    const { calls } = fakeServer({
      [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/3": ok(memoirePublie),
      "POST /api/memoires/3/archiver": ok({ ...memoirePublie, status: "archive" }),
    });
    renderApp("/memoires/3/modification");
    await userEvent.click(await screen.findByRole("button", { name: /Archiver/ }));
    const dialogue = screen.getByRole("dialog");
    expect(within(dialogue).getByText("Archiver ce mémoire ?")).toBeInTheDocument();
    await userEvent.click(within(dialogue).getByRole("button", { name: "Archiver" }));
    expect(await screen.findByText("Mémoire archivé.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST" && c.path === "/api/memoires/3/archiver")).toBe(true);
    expect(screen.getByLabelText("Thème")).toBeDisabled();
  });

  it("mémoire archivé : Restaurer n'est proposé qu'à l'administrateur", async () => {
    enableApi();
    fakeServer({ [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/4": ok(memoireArchive) });
    const vue = renderApp("/memoires/4/modification");
    expect(await screen.findByText(/Seul l'administrateur peut le restaurer/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Restaurer/ })).not.toBeInTheDocument();
    vue.unmount();

    fakeServer({ [ME]: ok(adminUser), [REFS]: ok(references), "GET /api/memoires/4": ok(memoireArchive) });
    renderApp("/memoires/4/modification");
    expect(await screen.findByRole("button", { name: /Restaurer/ })).toBeInTheDocument();
  });

  it("remplacer le PDF : refuse un autre format sans requête", async () => {
    enableApi();
    const { calls } = fakeServer({ [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/3": ok(memoirePublie) });
    renderApp("/memoires/3/modification");
    await screen.findByText("memoire_test.pdf");
    await userEvent.upload(screen.getByTestId("modif-pdf"), new File(["x"], "notes.docx"), { applyAccept: false });
    expect(await screen.findByText("Le fichier doit être un PDF.")).toBeInTheDocument();
    expect(calls.some((c) => c.path.endsWith("/pdf"))).toBe(false);
  });

  it("transition refusée par le serveur : message affiché", async () => {
    enableApi();
    fakeServer({
      [ME]: ok(staffUser), [REFS]: ok(references), "GET /api/memoires/3": ok(memoirePublie),
      "POST /api/memoires/3/depublier": fail(409, "transition_invalide", "Cette action n'est plus possible. Rechargez la page."),
    });
    renderApp("/memoires/3/modification");
    await userEvent.click(await screen.findByRole("button", { name: /Dépublier/ }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dépublier" }));
    expect(await screen.findByText("Cette action n'est plus possible. Rechargez la page.")).toBeInTheDocument();
  });
});
