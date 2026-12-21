import { type ReactNode } from "react";
import { cookieSession } from "../../api/v1";
import { demoMode } from "../../api/client";
import { AppShell } from "../../components/AppShell";
import { RequireAuth, RequireRole } from "../../components/Guards";
import "./admin.css";

export function AdminPage({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <RequireAuth>
      <RequireRole roles={["admin"]} action="accéder à cette page" reserved="à l’administrateur">
        <AppShell title={title}>
          <div className="admin-view">
            <header>
              <small>Administrer</small>
              <h2>{title}</h2>
              <p>{description}</p>
            </header>
            {cookieSession || demoMode ? (
              children
            ) : (
              <p role="alert">La session administrateur v1 est indisponible dans cette configuration.</p>
            )}
          </div>
        </AppShell>
      </RequireRole>
    </RequireAuth>
  );
}
