import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { session, studentUser } from "../test/fixtures";
import { renderApp } from "../test/renderApp";
import { fakeServer, ok } from "../test/server";

describe("Page d'accueil (/)", () => {
  it("présente MNEMIA à un visiteur non connecté, avec connexion et inscription", async () => {
    renderApp("/", { loggedIn: false });

    expect(await screen.findByRole("heading", { level: 1, name: "MNEMIA" })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Se connecter" })[0]).toHaveAttribute("href", "/connexion");
    expect(screen.getAllByRole("link", { name: "Créer un compte" })[0]).toHaveAttribute("href", "/inscription");
    expect(screen.getByRole("heading", { name: "Comment ça marche" })).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(4);
    expect(screen.getByRole("heading", { name: "Dr. Armielle Noulapeu Ngaffo" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Télécharger la liste des contributeurs (PDF)" }))
      .toHaveAttribute("href", "/contributeurs/liste-des-contributeurs.pdf");
  });

  it("envoie directement au catalogue un utilisateur déjà connecté", async () => {
    fakeServer({ "GET /api/v1/auth/me": ok(session(studentUser)) });
    renderApp("/");

    expect(await screen.findByRole("heading", { name: "Catalogue des mémoires" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Comment ça marche" })).not.toBeInTheDocument();
  });

  it("passe en anglais et retient ce choix", async () => {
    const user = userEvent.setup();
    renderApp("/", { loggedIn: false });

    await user.click(await screen.findByRole("button", { name: "EN" }));

    expect(screen.getByRole("button", { name: "EN" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getAllByRole("link", { name: "Log in" })[0]).toHaveAttribute("href", "/connexion");
    expect(screen.getByRole("heading", { name: "How it works" })).toBeInTheDocument();
    expect(localStorage.getItem("mnemia.langue")).toBe("en");
  });
});
