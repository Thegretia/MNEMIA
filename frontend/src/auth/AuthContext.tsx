import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { type SessionUser, sessionUser, v1 } from "../api/v1";
import { useToast } from "../components/Toast";
import { ApiError } from "../api/client";
import type { Role } from "../api/auth";
import { setUnauthorizedHandler } from "../api/client";

type Ctx = {
  user: SessionUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<SessionUser>;
  logout: () => Promise<boolean>;
  /** Relit la session sur le serveur (après un changement de profil, par exemple). */
  refresh: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
};

const AuthCtx = createContext<Ctx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [loading, setLoading] = useState(true);

  const toast = useToast();
  const clear = useCallback(() => setUser(null), []);
  const logout = useCallback(async () => {
    try { await v1("/auth/logout", "POST"); }
    catch (error) {
      // 401 (session déjà expirée) ou 403 (jeton CSRF absent ou périmé) : le serveur ne peut plus fermer
      // cette session, mais on ne doit pas laisser l'utilisateur bloqué : on vide l'état local.
      const sessionPerdue = error instanceof ApiError && (error.status === 401 || error.status === 403);
      if (!sessionPerdue) {
        toast("Déconnexion impossible. Réessayez.", "error");
        return false;
      }
    }
    clear();
    return true;
  }, [clear, toast]);

  useEffect(() => {
    setUnauthorizedHandler(clear);
    return () => setUnauthorizedHandler(null);
  }, [clear]);

  useEffect(() => {
    let active = true;

    sessionUser()
      .then(data => { if (active) setUser(data); })
      .catch(() => { if (active) clear(); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [clear]);

  const login = useCallback(async (email: string, password: string) => {
    const current = await sessionUser({ email, password });
    setUser(current);
    return current;
  }, []);

  const refresh = useCallback(async () => {
    try { setUser(await sessionUser()); } catch { /* la session reste telle quelle */ }
  }, []);

  const value = useMemo<Ctx>(() => ({
    user, loading, login, logout, refresh,
    hasRole: (...roles) => !!user && (user.roles.includes("admin") || roles.some((r) => user.roles.includes(r))),
  }), [user, loading, login, logout, refresh]);

  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}

export function useAuth() {
  const c = useContext(AuthCtx);
  if (!c) throw new Error("useAuth hors AuthProvider");
  return c;
}

export const initials = (name: string) => {
  const p = name.replace(/^(Pr\.|Dr\.)\s*/i, "").split(/\s+/).filter(Boolean);
  if (p.length === 0) return "?";
  return ((p[0][0] ?? "") + (p.length > 1 ? p[p.length - 1][0] : "")).toUpperCase();
};
