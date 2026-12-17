import { useEffect, useState } from "react";
import type { User } from "../api/auth";
import { ApiError } from "../api/client";
import { profileApi } from "../api/profile";
import { AppShell } from "../components/AppShell";
import { PasswordCard } from "../components/profile/PasswordCard";
import { ProfileForm } from "../components/profile/ProfileForm";
import { ProfileIdentity } from "../components/profile/ProfileIdentity";
import { IconRefresh } from "../components/Icon";
import { StatusAlert } from "../components/StatusAlert";
import "../styles/profile.css";

type State = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; user: User };

/** Interface 11 : « Mon profil ». Les données viennent de GET /api/auth/me, jamais d'un objet constant. */
export default function Profile() {
  const [state, setState] = useState<State>({ status: "loading" });

  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    profileApi.get()
      .then((user) => alive && setState({ status: "ready", user }))
      .catch((err) => alive && setState({
        status: "error",
        message: err instanceof ApiError ? err.message : "Impossible de charger votre profil.",
      }));
    return () => { alive = false; };
  }, [attempt]);

  const retry = () => { setState({ status: "loading" }); setAttempt((n) => n + 1); };

  return (
    <AppShell title="Mon profil">
      <h2 className="page-title">Mon profil</h2>
      <p className="page-lead">Consultez et modifiez vos informations.</p>

      <div className="profile-stack" aria-busy={state.status === "loading"}>
        {state.status === "loading" && (
          <>
            <span className="sr-only" role="status">Chargement du profil…</span>
            <div className="skeleton profile-skeleton" />
            <div className="skeleton profile-skeleton" />
          </>
        )}

        {state.status === "error" && (
          <div className="stack">
            <StatusAlert kind="error">{state.message}</StatusAlert>
            <button type="button" className="btn btn--outline btn--fit" onClick={retry}>
              <IconRefresh size={18} aria-hidden /> Réessayer
            </button>
          </div>
        )}

        {state.status === "ready" && (
          <>
            <section className="card profile-card" aria-label="Informations personnelles">
              <ProfileIdentity user={state.user} />
              <ProfileForm user={state.user} onSaved={(user) => setState({ status: "ready", user })} />
            </section>
            <PasswordCard />
          </>
        )}
      </div>
    </AppShell>
  );
}
