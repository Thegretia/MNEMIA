import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { adminUser, staffUser } from "../test/backupsFixtures";
import { session } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fakeServer, ok, refuse } from "../test/server";

const ME = "GET /api/v1/auth/me";
const STATS = "GET /api/v1/stats/overview";
const liste = (criteres: Record<string, string> = {}) => `GET /api/v1/admin/users?${new URLSearchParams({ ...criteres, page_size: "100" })}`;

/** Élément de GET /api/v1/admin/users, au format du serveur. */
const compte = (id: string, nom: string, roles: string[], statut = "active") => ({
  id, full_name: nom, email: `${id}@example.test`, matricule: null, grade: null, account_status: statut, email_verified: true,
  is_locked: false, last_login_at: null, created_at: "2026-10-12T09:00:00Z", roles, effective_roles: roles, role_assignments: [],
});
const page = (items: unknown[], total = items.length) => ({ items, total, page: 1, page_size: 100 });
const stats = {
  filters: {}, memories: { total: 0, by_publication_status: [], by_year: [] },
  accounts: { total: 52, by_status: [{ key: "active", count: 47 }, { key: "pending", count: 3 }, { key: "disabled", count: 2 }], by_role: [] },
};
const comptes = [
  compte("u-1", "Étudiante Test", ["student"]),
  compte("u-2", "Enseignant Test", ["teacher"]),
  compte("u-3", "Personnel Test", ["admin_staff", "teacher"], "pending"),
  compte("u-4", "Super Admin Test", ["super_admin"], "disabled"),
];

describe("Comptes et rôles : branchés sur le serveur", () => {
  it("affiche les comptes avec leur rôle le plus élevé, leur statut et leur date", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), [STATS]: ok(stats), [liste()]: ok(page(comptes)) });
    renderApp("/comptes");
    const ligne = async (nom: string) => (await screen.findByText(nom)).closest("tr")!;
    expect(await ligne("Étudiante Test")).toHaveTextContent("Étudiant");
    expect(await ligne("Étudiante Test")).toHaveTextContent("Actif");
    expect(await ligne("Étudiante Test")).toHaveTextContent("12 oct. 2026");
    expect(await ligne("Personnel Test")).toHaveTextContent("Personnel");
    expect(await ligne("Personnel Test")).toHaveTextContent("En attente");
    expect(await ligne("Super Admin Test")).toHaveTextContent("Administrateur");
    expect(await ligne("Super Admin Test")).toHaveTextContent("Désactivé");
    expect(screen.queryByText(/fictifs/)).not.toBeInTheDocument();
  });

  it("résumé : les totaux viennent du serveur, quels que soient les filtres", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), [STATS]: ok(stats), [liste()]: ok(page(comptes)) });
    renderApp("/comptes");
    const resume = await screen.findByRole("region", { name: "Résumé des comptes" });
    expect(await within(resume).findByText("52")).toBeInTheDocument();
    expect(within(resume).getByText("3")).toBeInTheDocument();
    expect(within(resume).getByText("47")).toBeInTheDocument();
  });

  it("filtres par rôle et par statut : envoyés au serveur sous leurs codes", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(adminUser)), [STATS]: ok(stats), [liste()]: ok(page(comptes)),
      [liste({ role: "teacher", status: "pending" })]: ok(page([compte("u-3", "Personnel Test", ["teacher"], "pending")])),
    });
    renderApp("/comptes");
    await screen.findByText("Étudiante Test");
    await userEvent.selectOptions(screen.getByLabelText("Filtrer par rôle"), "Enseignant");
    await userEvent.selectOptions(screen.getByLabelText("Filtrer par statut"), "En attente");
    expect(await screen.findByText("1 résultat")).toBeInTheDocument();
    expect(screen.queryByText("Étudiante Test")).not.toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("role=teacher") && c.path.includes("status=pending"))).toBe(true);
  });

  it("recherche par nom ou adresse : interroge le serveur après la saisie", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), [STATS]: ok(stats), [liste()]: ok(page(comptes)), [liste({ q: "super" })]: ok(page([comptes[3]])) });
    renderApp("/comptes");
    await screen.findByText("Étudiante Test");
    await userEvent.type(screen.getByRole("searchbox"), "super");
    expect(await screen.findByText("1 résultat", {}, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.getByText("Super Admin Test")).toBeInTheDocument();
  });

  it("aucun compte : message adapté", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), [STATS]: ok(stats), [liste()]: ok(page([])) });
    renderApp("/comptes");
    expect(await screen.findByText("Aucun compte à afficher.")).toBeInTheDocument();
  });

  it("refusés au personnel non administrateur, sans appeler le serveur", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(staffUser)) });
    renderApp("/comptes");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("/admin/users"))).toBe(false);
  });

  it("erreur du serveur : message clair, aucun faux compte", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), [STATS]: refuse(500, "Erreur interne."), [liste()]: refuse(500, "Erreur interne.") });
    renderApp("/comptes");
    expect(await screen.findByRole("alert")).toHaveTextContent("Comptes indisponibles");
    expect(screen.getByText("Liste indisponible.")).toBeInTheDocument();
  });
});

describe("Comptes et rôles : actions sur un compte", () => {
  it("valide un compte en attente, puis recharge la liste", async () => {
    document.cookie = "mnemia_csrf=test; path=/";
    let valide = false;
    const { calls } = fakeServer({
      [ME]: ok(session(adminUser)),
      [STATS]: ok(stats),
      [liste()]: () => ({ status: 200, body: page(valide ? [compte("u-3", "Personnel Test", ["admin_staff"], "active")] : [compte("u-3", "Personnel Test", ["admin_staff"], "pending")]) }),
      "POST /api/v1/admin/users/u-3/validate": () => { valide = true; return { status: 200, body: {} }; },
    });
    renderApp("/comptes");
    await userEvent.click(await screen.findByRole("button", { name: "Valider Personnel Test" }));
    expect(await screen.findByText("Compte validé : Personnel Test.")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(1);
    expect(await screen.findByRole("button", { name: "Désactiver Personnel Test" })).toBeInTheDocument();
  });

  it("demande confirmation avant de désactiver et affiche le refus du serveur", async () => {
    document.cookie = "mnemia_csrf=test; path=/";
    const { calls } = fakeServer({
      [ME]: ok(session(adminUser)),
      [STATS]: ok(stats),
      [liste()]: ok(page([compte("u-1", "Étudiante Test", ["student"])])),
      "POST /api/v1/admin/users/u-1/deactivate": refuse(409, "Dernier administrateur actif."),
    });
    renderApp("/comptes");
    await userEvent.click(await screen.findByRole("button", { name: "Désactiver Étudiante Test" }));
    const dialogue = await screen.findByRole("dialog");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
    await userEvent.click(within(dialogue).getByRole("button", { name: "Désactiver" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Dernier administrateur actif.");
  });
});
