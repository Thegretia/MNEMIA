import { afterEach, expect, it, vi } from "vitest";
import { screen, fireEvent, waitFor, within } from "@testing-library/react";
import { renderApp } from "../../test/renderApp";
import { fakeServer, ok, fail } from "../../test/server";
import { v1 } from "../../api/v1";

vi.mock("../../api/v1", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../api/v1")>()),
  cookieSession: true,
}));
const me = "GET /api/v1/auth/me";
const admin = ok({ full_name: "Compte de test", roles: ["administrator"] });
const list = (kind: string) => "GET /api/v1/references/" + kind + "?include_inactive=true";
const journal = "GET /api/v1/admin/audit-logs";
const first = journal + "?page=1&page_size=10";
const row = {
  id: "1",
  created_at: "2026-01-01T12:00:00Z",
  actor_name: "Compte test",
  actor_email: "secret@example.org",
  action: "reference.year_created",
  target_type: "academic_year",
  target_id: "secret-cible",
  details: { password: "secret-mdp", token: "secret-jeton" },
  outcome: "success",
};
afterEach(() => {
  document.cookie = "mnemia_csrf=; Max-Age=0; path=/";
});

it.each(["/references", "/journal"])("refuse %s au personnel sans charger ses données", async (path) => {
  const { calls } = fakeServer({ [me]: ok({ full_name: "Test", roles: ["admin_staff"] }) });
  renderApp(path);
  expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
  expect(calls.some((c) => /v1\/(references|admin)/.test(c.path))).toBe(false);
});
it("bloque les écritures sans CSRF et relit le cookie avant chaque mutation", async () => {
  const fetch = vi.fn(async (_url: string, _init?: RequestInit) => new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetch);
  await expect(v1("/references/years", "POST", { year: 2025 })).rejects.toMatchObject({ status: 403 });
  expect(fetch).not.toHaveBeenCalled();
  for (const csrf of ["test1", "test2"]) {
    document.cookie = "mnemia_csrf=" + csrf + "; path=/";
    await v1("/references/years/id", "PATCH", { is_active: false });
    const init = fetch.mock.calls[fetch.mock.calls.length - 1]?.[1];
    expect(new Headers(init?.headers).get("X-CSRF-Token")).toBe(csrf);
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  }
});
it("préserve une année utilisée après un conflit et propose la désactivation", async () => {
  document.cookie = "mnemia_csrf=test; path=/";
  const path = "/api/v1/references/years/abc";
  const { calls } = fakeServer({
    [me]: admin,
    [list("years")]: ok([{ id: "abc", year: 2025, is_active: true }]),
    [list("programs")]: ok([]),
    [list("teachers")]: ok([]),
    ["DELETE " + path]: fail(409, "in_use", "secret"),
    ["PATCH " + path]: ok({}),
  });
  renderApp("/references");
  fireEvent.click(await screen.findByRole("button", { name: "Gérer 2025" }));
  fireEvent.click(screen.getByText("Supprimer"));
  // Une vraie fenêtre de confirmation (et non window.confirm) : rien n'est supprimé avant le second clic.
  const dialogue = await screen.findByRole("dialog");
  expect(calls.some((c) => c.method === "DELETE")).toBe(false);
  fireEvent.click(within(dialogue).getByText("Supprimer définitivement"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Suppression refusée");
  expect(screen.getByText("Aucune filière.")).toBeInTheDocument();
  expect(screen.queryByText("Mémoires", { selector: "th" })).toBeNull();
  fireEvent.click(screen.getByText("Désactiver"));
  await waitFor(() =>
    expect(calls).toContainEqual(expect.objectContaining({ method: "PATCH", path, body: { is_active: false } })),
  );
});
it("isole une panne d’une liste et permet de réessayer", async () => {
  let failed = true;
  fakeServer({
    [me]: admin,
    [list("programs")]: () => (failed ? "network-error" : ok([])()),
    [list("years")]: ok([]),
    [list("teachers")]: ok([]),
  });
  renderApp("/references");
  expect(await screen.findByText("Aucun enseignant.")).toBeInTheDocument();
  failed = false;
  fireEvent.click(await screen.findByText("Réessayer"));
  expect(await screen.findByText("Aucune filière.")).toBeInTheDocument();
});
it("respecte la pagination serveur et masque les détails, e-mails et cibles non UUID", async () => {
  const { calls } = fakeServer({
    [me]: admin,
    [journal + "/actions"]: ok([]),
    [first]: ok({ items: [row], total: 2, page: 1, page_size: 1 }),
    [journal + "?page=2&page_size=10"]: ok({
      items: [{ ...row, outcome: "denied" }],
      total: 2,
      page: 2,
      page_size: 1,
    }),
  });
  renderApp("/journal");
  expect(await screen.findByText("Réussi")).toBeInTheDocument();
  expect(document.body.textContent).not.toContain("secret");
  fireEvent.click(screen.getByText("Suivant"));
  expect(await screen.findByText("Refusé")).toBeInTheDocument();
  expect(calls.every((c) => c.method === "GET")).toBe(true);
});
it("affiche une erreur neutre et rejette les dates inversées", async () => {
  fakeServer({ [me]: admin, [journal + "/actions"]: ok([]), [first]: fail(500, "test", "secret") });
  renderApp("/journal");
  expect(await screen.findByRole("alert")).not.toHaveTextContent("secret");
  fireEvent.change(screen.getByLabelText("Du"), { target: { value: "2026-03-01" } });
  fireEvent.change(screen.getByLabelText("Au"), { target: { value: "2026-02-01" } });
  expect(screen.getByRole("alert")).toHaveTextContent("date de début");
});
