import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import { session, studentUser } from "../../test/fixtures";
import { fichier, lot, staffUser } from "../../test/gestionFixtures";
import { renderApp } from "../../test/renderApp";
import { fail, fakeServer, ok, refuse } from "../../test/server";

const ME = "GET /api/v1/auth/me";
const LOT = "GET /api/v1/staff/imports/lot-1";
const champFichiers = () => document.querySelector<HTMLInputElement>('input[type="file"]')!;
/** Le serveur n'a pas de route « dernier lot » : l'écran retrouve le dernier envoi grâce à ce repère. */
const dernierEnvoi = (id = "lot-1") => localStorage.setItem("mnemia_dernier_import", JSON.stringify({ id, tailles: {} }));

afterEach(() => localStorage.clear());

describe("Import (tâche 13)", () => {
  it("est refusé à un étudiant, sans appeler l'API d'import", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)) });
    renderApp("/import");
    expect(await screen.findByText("ERREUR 403")).toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("/imports"))).toBe(false);
  });

  it("est ouvert à l'administrateur ; sans envoi précédent, aucun appel", async () => {
    const { calls } = fakeServer({ [ME]: ok(session({ ...staffUser, roles: ["admin"] })) });
    renderApp("/import");
    expect(await screen.findByRole("heading", { name: "Importer des mémoires" })).toBeInTheDocument();
    expect(calls.some((c) => c.path.includes("/imports"))).toBe(false);
  });

  it("refuse un mauvais format et un fichier vide avec leur motif, sans rien envoyer", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(staffUser)) });
    renderApp("/import");
    await screen.findByRole("heading", { name: "Importer des mémoires" });
    await userEvent.setup({ applyAccept: false }).upload(champFichiers(), [new File(["x"], "notes.docx"), new File([], "vide.pdf")]);
    expect(await screen.findByText(/notes\.docx \(format non autorisé : PDF uniquement/)).toBeInTheDocument();
    expect(screen.getByText(/vide\.pdf \(fichier vide\)/)).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("envoie les PDF en un lot, avec une clé d'idempotence, puis suit le lot", async () => {
    let entetes: Headers | null = null;
    const { calls } = fakeServer({
      [ME]: ok(session(staffUser)),
      "POST /api/v1/staff/imports/batch": () => ({ status: 202, body: lot([fichier({ status: "queued", progress: 0, memory_id: null })], "queued") }),
      [LOT]: ok(lot([fichier()])),
    });
    const fetchOrigine = window.fetch;
    window.fetch = (input, init) => {
      if (String(input).endsWith("/batch")) entetes = new Headers(init?.headers);
      return fetchOrigine(input, init);
    };
    renderApp("/import");
    await screen.findByRole("heading", { name: "Importer des mémoires" });
    await userEvent.upload(champFichiers(), new File(["%PDF-1.7"], "memoire-test.pdf", { type: "application/pdf" }));
    expect(await screen.findByText("Dans la file d'attente")).toBeInTheDocument();
    expect(entetes!.get("Idempotency-Key")).toBeTruthy();
    expect(calls.find((c) => c.method === "POST")?.csrf).toBe("csrf-de-test");
    expect(JSON.parse(localStorage.getItem("mnemia_dernier_import")!).id).toBe("lot-1");
    expect(await screen.findByRole("link", { name: "Vérifier" }, { timeout: 3000 })).toHaveAttribute("href", "/revue/12");
    expect(await screen.findByText(/Import terminé : 1 fiche à vérifier/)).toBeInTheDocument();
  });

  it("propose l'action adaptée au statut et relance un fichier en échec technique", async () => {
    dernierEnvoi();
    const echoue = fichier({ job_id: "job-2", filename: "b.pdf", status: "failed", memory_id: null, error_message: "Le service de traitement est indisponible." });
    const inconnu = fichier({ job_id: "job-3", filename: "c.pdf", status: "not_recognized", memory_id: null, error_message: "PDF illisible." });
    const refuseServeur = fichier({ job_id: "job-4", filename: "d.pdf", status: "failed", document_status: "rejected", memory_id: null, error_message: "Seuls les fichiers PDF sont acceptés." });
    const { calls } = fakeServer({
      [ME]: ok(session(staffUser)),
      [LOT]: ok(lot([fichier(), echoue, inconnu, refuseServeur])),
      "POST /api/v1/staff/imports/jobs/job-2/retry": ok(lot([fichier(), fichier({ job_id: "job-2", filename: "b.pdf", memory_id: "13" }), inconnu, refuseServeur])),
    });
    renderApp("/import");
    expect(await screen.findByRole("link", { name: "Vérifier" })).toHaveAttribute("href", "/revue/12");
    expect(screen.getByText("Le service de traitement est indisponible.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Saisir à la main" })).toHaveAttribute("href", "/revue/nouveau?fichier=job-3");
    expect(screen.getByText(/d\.pdf \(seuls les fichiers PDF sont acceptés\)/)).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Relancer" })).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Relancer" }));
    expect(calls.filter((c) => c.method === "POST").map((c) => c.path)).toEqual(["/api/v1/staff/imports/jobs/job-2/retry"]);
  });

  it("lot introuvable (effacé ou d'un autre compte) : repart d'un écran vide", async () => {
    dernierEnvoi();
    fakeServer({ [ME]: ok(session(staffUser)), [LOT]: refuse(404, "Lot ou fichier introuvable.") });
    renderApp("/import");
    expect(await screen.findByRole("heading", { name: "Importer des mémoires" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Glissez un ou plusieurs fichiers ici" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(localStorage.getItem("mnemia_dernier_import")).toBeNull();
  });

  it("route d'envoi absente du serveur : le dit clairement", async () => {
    fakeServer({ [ME]: ok(session(staffUser)) });
    renderApp("/import");
    await screen.findByRole("heading", { name: "Importer des mémoires" });
    await userEvent.upload(champFichiers(), new File(["%PDF-1.7"], "memoire-test.pdf", { type: "application/pdf" }));
    expect(await screen.findByText("L'import n'est pas encore disponible côté serveur.")).toBeInTheDocument();
  });

  it("ramène à la connexion quand la session a expiré", async () => {
    dernierEnvoi();
    fakeServer({ [ME]: ok(session(staffUser)), [LOT]: fail(401, "session_expired", "Votre session a expiré.") });
    renderApp("/import");
    expect(await screen.findByRole("button", { name: /se connecter/i })).toBeInTheDocument();
  });
});
