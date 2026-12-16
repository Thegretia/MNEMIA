import React from 'react';
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import ResetPasswordPage from "../pages/ReinitialisationMotDePasse/ReinitialisationMotDePasse";

vi.mock("../services/authApi", () => ({ resetPassword: vi.fn() }));
import { resetPassword } from "../services/authApi";

const setup = (url = "/reset-password?token=tok") =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/connexion" element={<p>Page de connexion</p>} />
      </Routes>
    </MemoryRouter>
  );
const fill = async (p, c) => {
  await userEvent.type(screen.getByLabelText("Nouveau mot de passe", { selector: "input" }), p);
  await userEvent.type(screen.getByLabelText("Confirmer le mot de passe", { selector: "input" }), c);
  await userEvent.click(screen.getByRole("button", { name: /enregistrer et se connecter/i }));
};
beforeEach(() => vi.clearAllMocks());

test("jeton absent : lien inutilisable", () => {
  setup("/reset-password");
  expect(screen.getByRole("alert")).toHaveTextContent(/n'est pas valide/i);
});

test("règles visibles et se cochent en direct + toggle afficher/masquer", async () => {
  setup();
  const pwd = screen.getByLabelText("Nouveau mot de passe", { selector: "input" });
  expect(pwd).toHaveAttribute("type", "password");
  const rule = (name) => screen.getByText(name).closest("li");
  expect(rule("Au moins 8 caractères")).toHaveAttribute("class", expect.stringContaining("rule"));
  await userEvent.type(pwd, "Abcdefg1");
  expect(rule("Au moins 8 caractères")).toHaveAttribute("class", expect.stringContaining("rule--ok"));
  expect(rule("Une majuscule")).toHaveAttribute("class", expect.stringContaining("rule--ok"));
  expect(rule("Une minuscule")).toHaveAttribute("class", expect.stringContaining("rule--ok"));
  expect(rule("Un chiffre")).toHaveAttribute("class", expect.stringContaining("rule--ok"));
  await userEvent.click(screen.getByRole("button", { name: "Afficher le mot de passe" }));
  expect(pwd).toHaveAttribute("type", "text");
  await userEvent.click(screen.getByRole("button", { name: "Masquer le mot de passe" }));
  expect(pwd).toHaveAttribute("type", "password");
});

test("mots de passe différents : erreur, aucun appel", async () => {
  setup();
  await fill("Abcdefg1", "Autre1234");
  expect(screen.getByText(/sont différents/i)).toBeInTheDocument();
  expect(resetPassword).not.toHaveBeenCalled();
});

test("mot de passe faible côté client : refusé", async () => {
  setup();
  await fill("abc", "abc");
  expect(screen.getByRole("alert")).toHaveTextContent(/ne respecte pas les règles/i);
  expect(resetPassword).not.toHaveBeenCalled();
});

test("succès : appel avec jeton puis redirection vers /login", async () => {
  resetPassword.mockResolvedValue({});
  setup();
  await fill("Abcdefg1", "Abcdefg1");
  expect(resetPassword).toHaveBeenCalledWith("tok", "Abcdefg1");
  expect(await screen.findByText("Page de connexion")).toBeInTheDocument();
});

test("jeton expiré renvoyé par le serveur : proposer un nouveau lien", async () => {
  resetPassword.mockRejectedValue(Object.assign(new Error(), { code: "TOKEN_EXPIRED" }));
  setup();
  await fill("Abcdefg1", "Abcdefg1");
  expect(await screen.findByRole("link", { name: /nouveau lien/i })).toBeInTheDocument();
});

test("mot de passe refusé par le serveur : message, formulaire conservé", async () => {
  resetPassword.mockRejectedValue(Object.assign(new Error(), { code: "WEAK_PASSWORD" }));
  setup();
  await fill("Abcdefg1", "Abcdefg1");
  expect(await screen.findByRole("alert")).toHaveTextContent(/ne respecte pas les règles/i);
  expect(screen.getByLabelText("Nouveau mot de passe", { selector: "input" })).toHaveValue("Abcdefg1");
});

test("la page reprend les textes de la maquette", () => {
  setup();
  expect(screen.getByText("Étape 2 — depuis le lien reçu")).toBeInTheDocument();
  expect(screen.getByText("Choisissez un nouveau mot de passe pour votre compte.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Enregistrer et se connecter" })).toBeInTheDocument();
});


