import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { adminUser, staffUser } from "../test/backupsFixtures";
import { session, studentUser } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fakeServer, ok, refuse } from "../test/server";

const ME = "GET /api/v1/auth/me";
const STATS = "GET /api/v1/stats/overview";

/** Réponse de GET /api/v1/stats/overview, au format du serveur. */
const apercu = {
  filters: { year_from: null, year_to: null, program_id: null },
  memories: {
    total: 31,
    by_publication_status: [{ key: "needs_review", count: 4 }, { key: "published", count: 24 }, { key: "unpublished", count: 2 }, { key: "archived", count: 1 }],
    by_access_level: [{ key: "normal", count: 31 }], by_review_status: [], by_program: [], by_supervisor: [],
    by_year: [{ year: 2026, total: 12, published: 10 }, { year: null, total: 3, published: 0 }, { year: 2024, total: 16, published: 14 }],
  },
  accounts: { total: 52, by_status: [{ key: "active", count: 49 }, { key: "pending", count: 3 }], by_role: [] },
  processing: { import_batches_by_status: [], jobs_by_status: [] },
};

describe("Statistiques : branchées sur le serveur", () => {
  it("affiche les indicateurs et les graphiques calculés par le serveur", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [STATS]: ok(apercu) });
    renderApp("/statistiques");
    const indicateurs = await screen.findByRole("region", { name: "Indicateurs clés" });
    expect(await within(indicateurs).findByText("24")).toBeInTheDocument();
    expect(within(indicateurs).getByText("4")).toBeInTheDocument();
    expect(within(indicateurs).getByText("49")).toBeInTheDocument();
    expect(within(indicateurs).getByText("31")).toBeInTheDocument();
    expect(screen.queryByText(/fictifs/)).not.toBeInTheDocument();
  });

  it("classe les dépôts du plus ancien au plus récent, sans année en dernier", async () => {
    fakeServer({ [ME]: ok(session(adminUser)), [STATS]: ok(apercu) });
    renderApp("/statistiques");
    const graphique = await screen.findByRole("img", { name: /Graphique des dépôts/ });
    expect(graphique).toHaveAccessibleName("Graphique des dépôts : 16 en 2024, 12 en 2026, 3 en Année non renseignée.");
    expect(screen.getByText("3 années")).toBeInTheDocument();
  });

  it("répartit les fiches par état", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [STATS]: ok(apercu) });
    renderApp("/statistiques");
    const liste = (await screen.findByText("Publiés")).closest("ul")!;
    expect(within(liste).getByText("Publiés").closest("li")).toHaveTextContent("24");
    expect(within(liste).getByText("Dépubliés").closest("li")).toHaveTextContent("2");
    expect(within(liste).getByText("Archivés").closest("li")).toHaveTextContent("1");
  });

  it("refusées à un étudiant, sans appeler le serveur", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)) });
    renderApp("/statistiques");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("/stats"))).toBe(false);
  });

  it("erreur du serveur : message clair, indicateurs à « — »", async () => {
    fakeServer({ [ME]: ok(session(staffUser)), [STATS]: refuse(500, "Erreur interne.") });
    renderApp("/statistiques");
    expect(await screen.findByRole("alert")).toHaveTextContent("Statistiques indisponibles");
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(4);
  });
});
