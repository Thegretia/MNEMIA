import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { profil, session, studentUser, teacherUser } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fail, fakeServer, ok, refuse } from "../test/server";

const ME = "GET /api/v1/auth/me";
const PROFIL = "GET /api/v1/profile";

async function openProfile() {
  renderApp("/profil");
  await screen.findByRole("heading", { name: "Informations" });
}

describe("Interface 11 : Mon profil", () => {
  it("charge le profil de l'utilisateur connecté (étudiant : matricule)", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)) });
    await openProfile();
    expect(screen.getByLabelText("Nom complet")).toHaveValue(studentUser.full_name);
    expect(screen.getByLabelText("Adresse électronique")).toHaveValue(studentUser.email);
    expect(screen.getByLabelText("Matricule")).toHaveValue(studentUser.identifier);
    expect(screen.queryByLabelText("Grade")).not.toBeInTheDocument();
    const chips = screen.getByRole("list", { name: "Rôles et statut du compte" });
    expect(within(chips).getByText("Étudiant(e)")).toBeInTheDocument();
    expect(within(chips).getByText("Actif")).toBeInTheDocument();
    expect(calls.map((c) => c.path)).toEqual(["/api/v1/auth/me", "/api/v1/profile"]);
  });

  it("affiche le grade pour un enseignant, sans matricule", async () => {
    fakeServer({ [ME]: ok(session(teacherUser)), [PROFIL]: ok(profil(teacherUser)) });
    await openProfile();
    expect(screen.getByLabelText("Grade")).toHaveValue(teacherUser.identifier);
    expect(screen.queryByLabelText("Matricule")).not.toBeInTheDocument();
  });

  it("enregistre uniquement les champs modifiés et confirme le succès", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)),
      "PATCH /api/v1/profile": (body) => ({ status: 200, body: { ...profil(studentUser), ...(body as object) } }),
    });
    await openProfile();
    const name = screen.getByLabelText("Nom complet");
    expect(name).not.toHaveAttribute("readonly");
    expect(screen.getByLabelText("Adresse électronique")).toHaveAttribute("readonly");
    await userEvent.clear(name);
    await userEvent.type(name, "Nom   Modifié  Test");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText("Vos informations ont été enregistrées.")).toBeInTheDocument();
    const patch = calls.find((c) => c.method === "PATCH");
    expect(patch?.body).toEqual({ full_name: "Nom Modifié Test" });
    expect(patch?.csrf).toBe("csrf-de-test");
    expect(screen.getByText("Nom Modifié Test", { selector: ".profile-id__name" })).toBeInTheDocument();
  });

  it("erreur serveur : message d'erreur, valeurs conservées, aucun faux succès", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)), "PATCH /api/v1/profile": fail(500, "server_error", "Une erreur est survenue. Réessayez dans un instant.") });
    await openProfile();
    const name = screen.getByLabelText("Nom complet");
    await userEvent.clear(name);
    await userEvent.type(name, "Nouveau Nom");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Une erreur est survenue");
    expect(name).toHaveValue("Nouveau Nom");
    expect(screen.queryByText("Vos informations ont été enregistrées.")).not.toBeInTheDocument();
  });

  it("coupure réseau : message clair, valeurs conservées", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)), "PATCH /api/v1/profile": () => "network-error" });
    await openProfile();
    const name = screen.getByLabelText("Nom complet");
    await userEvent.type(name, " Bis");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Connexion perdue");
    expect(name).toHaveValue(`${studentUser.full_name} Bis`);
  });

  it("refus de validation du serveur (422) : erreur affichée sous le champ", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)), "PATCH /api/v1/profile": refuse(422, [{ loc: ["body", "matricule"], msg: "Value error, Matricule trop long.", type: "value_error" }]) });
    await openProfile();
    await userEvent.type(screen.getByLabelText("Matricule"), "X");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText("Matricule trop long.")).toBeInTheDocument();
    expect(screen.getByLabelText("Matricule")).toHaveAttribute("aria-invalid", "true");
  });

  it("le grade d'un enseignant part dans `grade`, et un texte d'erreur du serveur est affiché tel quel", async () => {
    const { calls } = fakeServer({
      [ME]: ok(session(teacherUser)), [PROFIL]: ok(profil(teacherUser)), "PATCH /api/v1/profile": refuse(409, "Message du serveur."),
    });
    await openProfile();
    await userEvent.type(screen.getByLabelText("Grade"), " bis");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText("Message du serveur.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ grade: "Grade de test bis" });
  });

  it("route déclarée active mais absente du serveur (404) : « non disponible », pas de succès", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)) });
    await openProfile();
    await userEvent.type(screen.getByLabelText("Nom complet"), " Bis");
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(await screen.findByText(/pas encore disponible côté serveur. Aucune modification/)).toBeInTheDocument();
    expect(screen.queryByText("Vos informations ont été enregistrées.")).not.toBeInTheDocument();
  });

  it("validation : nom vide refusé sans appel au serveur", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)) });
    await openProfile();
    await userEvent.clear(screen.getByLabelText("Nom complet"));
    await userEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    expect(screen.getByText("Saisissez votre nom complet.")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "PATCH")).toHaveLength(0);
  });

  it("mot de passe : la confirmation doit correspondre (aucune requête)", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)) });
    await openProfile();
    await userEvent.type(screen.getByLabelText("Mot de passe actuel"), "ancienMdp1");
    await userEvent.type(screen.getByLabelText("Nouveau mot de passe"), "nouveauMdp2");
    await userEvent.type(screen.getByLabelText("Confirmer le nouveau mot de passe"), "autreMdp3");
    await userEvent.click(screen.getByRole("button", { name: /Changer le mot de passe/ }));
    expect(screen.getByText("Les mots de passe ne correspondent pas.")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });

  it("mot de passe : succès confirmé par le serveur, champs sensibles vidés", async () => {
    const { calls } = fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)), "POST /api/v1/profile/password": ok() });
    await openProfile();
    const fields = ["Mot de passe actuel", "Nouveau mot de passe", "Confirmer le nouveau mot de passe"].map((l) => screen.getByLabelText(l));
    fields.forEach((f) => expect(f).toHaveAttribute("type", "password"));
    await userEvent.type(fields[0], "ancienMdp1");
    await userEvent.type(fields[1], "nouveauMdp2");
    await userEvent.type(fields[2], "nouveauMdp2");
    await userEvent.click(screen.getByRole("button", { name: /Changer le mot de passe/ }));
    expect(await screen.findByText("Votre mot de passe a été modifié.")).toBeInTheDocument();
    fields.forEach((f) => expect(f).toHaveValue(""));
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      current_password: "ancienMdp1", new_password: "nouveauMdp2",
    });
    expect(calls.every((c) => !c.path.includes("Mdp"))).toBe(true); // jamais dans l'URL
  });

  it("mot de passe actuel incorrect : erreur sur le champ, pas de succès", async () => {
    fakeServer({ [ME]: ok(session(studentUser)), [PROFIL]: ok(profil(studentUser)), "POST /api/v1/profile/password": refuse(400, "Le mot de passe actuel est incorrect.") });
    await openProfile();
    await userEvent.type(screen.getByLabelText("Mot de passe actuel"), "mauvais1");
    await userEvent.type(screen.getByLabelText("Nouveau mot de passe"), "nouveauMdp2");
    await userEvent.type(screen.getByLabelText("Confirmer le nouveau mot de passe"), "nouveauMdp2");
    await userEvent.click(screen.getByRole("button", { name: /Changer le mot de passe/ }));
    expect(await screen.findByText("Le mot de passe actuel est incorrect.")).toBeInTheDocument();
    expect(screen.queryByText("Votre mot de passe a été modifié.")).not.toBeInTheDocument();
  });

  it("session expirée : retour à la page de connexion", async () => {
    fakeServer({ [ME]: refuse(401, "Session invalide ou expirée.") });
    renderApp("/profil");
    expect(await screen.findByRole("heading", { name: "Connexion" })).toBeInTheDocument();
  });

  it("non connecté : redirection vers la connexion, aucune requête profil", async () => {
    const { calls } = fakeServer({});
    renderApp("/profil", { loggedIn: false });
    expect(await screen.findByRole("heading", { name: "Connexion" })).toBeInTheDocument();
    expect(calls.map((c) => c.path)).toEqual(["/api/v1/auth/me"]);
  });
});
