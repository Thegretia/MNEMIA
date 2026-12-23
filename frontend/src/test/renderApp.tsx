import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { ToastProvider } from "../components/Toast";

/** Monte l'application réelle (routes, garde, AuthProvider) sur une URL donnée. */
export function renderApp(path: string | { pathname: string; state?: unknown }, { loggedIn = true } = {}) {
  if (loggedIn) document.cookie = "mnemia_csrf=csrf-de-test; path=/";
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  );
}
