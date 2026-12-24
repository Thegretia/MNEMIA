import React from 'react';
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import ForgotPasswordPage from "../pages/MotDePasseOublie/MotDePasseOublie";

vi.mock("../services/authApi", () => ({ requestPasswordReset: vi.fn() }));
import { requestPasswordReset } from "../services/authApi";
const setup = () => render(<MemoryRouter><ForgotPasswordPage /></MemoryRouter>);
beforeEach(() => vi.clearAllMocks());

test("e-mail invalide : erreur, aucun appel", async () => {
  setup();
  await userEvent.type(screen.getByLabelText(/adresse électronique/i), "pas-un-mail");
  await userEvent.click(screen.getByRole("button", { name: /envoyer le lien/i }));
  expect(screen.getByRole("alert")).toHaveTextContent(/adresse e-mail valide/i);
  expect(requestPasswordReset).not.toHaveBeenCalled();
});

test("succès : message neutre", async () => {
  requestPasswordReset.mockResolvedValue({});
  setup();
  await userEvent.type(screen.getByLabelText(/adresse électronique/i), "a@b.cm");
  await userEvent.click(screen.getByRole("button", { name: /envoyer le lien/i }));
  expect(await screen.findByText(/si un compte existe pour cette adresse, un lien vient d'être envoyé/i)).toBeInTheDocument();
  expect(requestPasswordReset).toHaveBeenCalledWith("a@b.cm");
});

test("adresse inconnue/erreur serveur : même message neutre (ne révèle pas l'existence du compte)", async () => {
  requestPasswordReset.mockRejectedValue(new Error("unknown"));
  setup();
  await userEvent.type(screen.getByLabelText(/adresse électronique/i), "inconnu@b.cm");
  await userEvent.click(screen.getByRole("button", { name: /envoyer le lien/i }));
  expect(await screen.findByText(/si un compte existe pour cette adresse, un lien vient d'être envoyé/i)).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByLabelText(/adresse électronique/i)).toHaveValue("inconnu@b.cm");
});

test("la page reprend les textes de la maquette", () => {
  setup();
  expect(screen.getByText("Étape 1")).toBeInTheDocument();
  expect(screen.getByText("Saisissez votre adresse : nous vous enverrons un lien de réinitialisation.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /retour à la connexion/i })).toHaveAttribute("href", "/connexion");
});

