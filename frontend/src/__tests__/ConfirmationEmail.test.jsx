import React from 'react';
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import ConfirmEmailPage from "../pages/ConfirmationEmail/ConfirmationEmail";

vi.mock("../services/authApi", () => ({ confirmEmail: vi.fn() }));
import { confirmEmail } from "../services/authApi";

const renderAt = (url) => render(<MemoryRouter initialEntries={[url]}><ConfirmEmailPage /></MemoryRouter>);
const fail = (code) => Object.assign(new Error(code), { code });

beforeEach(() => vi.clearAllMocks());

test("affiche la vérification en cours puis succès: adresse confirmée mais compte en attente", async () => {
  let resolve;
  confirmEmail.mockReturnValue(new Promise((r) => { resolve = r; }));
  renderAt("/confirm-email?token=abc");
  expect(screen.getByRole("status")).toHaveTextContent(/vérification de votre lien en cours/i);
  resolve({ email: "line.ngobassa@enspd-udo.cm", profil: "etudiant" });
  expect(await screen.findByText(/votre compte n'est pas encore validé/i)).toBeInTheDocument();
  expect(screen.getByText(/adresse e-mail est confirmée/i)).toBeInTheDocument();
  expect(screen.getByText(/connexion reste impossible tant qu'un administrateur/i)).toBeInTheDocument();
  expect(screen.getByText("Validation par l'administration")).toBeInTheDocument();
  expect(screen.getByText("Étudiant · line.ngobassa@enspd-udo.cm")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: /retour à la connexion/i })).toHaveAttribute("href", "/connexion");
  expect(confirmEmail).toHaveBeenCalledWith("abc");
});

test("jeton absent : lien invalide, aucun appel API", () => {
  renderAt("/confirm-email");
  expect(screen.getByRole("alert")).toHaveTextContent(/adresse complète/i);
  expect(confirmEmail).not.toHaveBeenCalled();
});

test.each([
  ["TOKEN_EXPIRED", /n'est plus valide/i],
  ["TOKEN_USED", /déjà été utilisé/i],
  ["TOKEN_INVALID", /adresse complète/i],
])("erreur %s affiche un message distinct", async (code, msg) => {
  confirmEmail.mockRejectedValue(fail(code));
  renderAt("/confirm-email?token=x");
  expect(await screen.findByRole("alert")).toHaveTextContent(msg);
});

test("erreur réseau : bouton Réessayer relance l'appel", async () => {
  confirmEmail.mockRejectedValueOnce(fail("NETWORK")).mockResolvedValueOnce({});
  renderAt("/confirm-email?token=x");
  expect(await screen.findByRole("alert")).toHaveTextContent(/joindre le serveur/i);
  await userEvent.click(screen.getByRole("button", { name: /réessayer/i }));
  expect(await screen.findByText(/votre compte n'est pas encore validé/i)).toBeInTheDocument();
  expect(confirmEmail).toHaveBeenCalledTimes(2);
});


