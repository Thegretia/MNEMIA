import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { type SessionUser, cookieSession, sessionUser, v1 } from "../api/v1";
import { useToast } from "../components/Toast";
import { ApiError } from "../api/client";
import { authApi, type Role } from "../api/auth";
import { setUnauthorizedHandler, tokenStore } from "../api/client";

type Ctx = {
  user: SessionUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<SessionUser>;
  logout: () => Promise<boolean>;
  hasRole: (...roles: Role[]) => boolean;
};

const AuthCtx = createContext<Ctx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [loading, setLoading] = useState<boolean>(cookieSession || !!tokenStore.get());

  const toast = useToast();
  const clear = useCallback(() => { if (!cookieSession) tokenStore.clear(); setUser(null); }, []);
  const logout = useCallback(async () => {
    if (cookieSession) {
      try { await v1("/auth/logout", "POST"); }
      catch (error) {
        if (!(error instanceof ApiError && error.status === 401)) {
          toast("Déconnexion impossible. Réessayez.", "error");
          return false;
        }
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
    if (!cookieSession && !tokenStore.get()) return;
    let active = true;

    (cookieSession ? sessionUser() : authApi.me())
      .then(data => { if (active) setUser(data); })
      .catch(() => { if (active) clear(); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [clear]);

  const login = useCallback(async (email: string, password: string) => {
    if (cookieSession) {
      const current = await sessionUser({ email, password });
      setUser(current);
      return current;
    }
    const res = await authApi.login(email, password);
    tokenStore.set(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const value = useMemo<Ctx>(() => ({
    user, loading, login, logout,
    hasRole: (...roles) => !!user && (user.roles.includes("admin") || roles.some((r) => user.roles.includes(r))),
  }), [user, loading, login, logout]);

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
