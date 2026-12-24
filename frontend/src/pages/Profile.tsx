import { useEffect, useId, useState } from "react";
import { MonitorSmartphone, Share } from "lucide-react";
import type { User } from "../api/auth";
import { ApiError } from "../api/client";
import { profileApi } from "../api/profile";
import { useAuth } from "../auth/AuthContext";
import { AppShell } from "../components/AppShell";
import { PasswordCard } from "../components/profile/PasswordCard";
import { ProfileForm } from "../components/profile/ProfileForm";
import { ProfileIdentity } from "../components/profile/ProfileIdentity";
import { IconRefresh } from "../components/Icon";
import { StatusAlert } from "../components/StatusAlert";
import { usePwaInstall } from "../hooks/usePwaInstall";
import "../styles/profile.css";

type State = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; user: User };

/** Interface 11 : « Mon profil ». Les données viennent de GET /api/auth/me, jamais d'un objet constant. */
export default function Profile() {
  const { canInstall, install } = usePwaInstall();
  const { refresh } = useAuth();
  const [aideInstallation, setAideInstallation] = useState(false);
  const installationId = useId();
  const installee = window.matchMedia?.("(display-mode: standalone)").matches === true || (navigator as Navigator & { standalone?: boolean }).standalone === true;
  const apple = /iPhone|iPad|iPod/i.test(navigator.userAgent) || (/Macintosh/i.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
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
      <div className="profile-page">
      <h2 className="page-title">Mon profil</h2>
      <p className="page-lead">Consultez et modifiez vos informations.</p>

      {!installee && <section className="card profile-install" aria-labelledby="profile-install-title">
        <span className="profile-install__icon"><MonitorSmartphone size={20} aria-hidden="true" /></span>
        <div className="profile-install__body">
          <h3 id="profile-install-title">Installer MNEMIA</h3>
          <p>Ajoutez l’application à votre écran d’accueil pour la retrouver plus rapidement.</p>
          <button type="button" className="btn btn--outline btn--fit" aria-expanded={!canInstall && aideInstallation} aria-controls={installationId} onClick={() => canInstall ? void install() : setAideInstallation((open) => !open)}>
            <MonitorSmartphone size={17} aria-hidden="true" /> {canInstall ? "Installer l’application" : "Voir comment l’installer"}
          </button>
          {!canInstall && aideInstallation && <p id={installationId} className="profile-install__help">{apple ? <>Dans Safari, touchez <Share size={15} aria-hidden="true" /> <strong>Partager</strong>, puis <strong>Sur l’écran d’accueil</strong>.</> : <>Ouvrez le menu de votre navigateur, puis choisissez <strong>Installer l’application</strong> ou <strong>Ajouter à l’écran d’accueil</strong>.</>}</p>}
        </div>
      </section>}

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
              <ProfileForm user={state.user} onSaved={(user) => { setState({ status: "ready", user }); void refresh(); }} />
            </section>
            <PasswordCard />
          </>
        )}
      </div>
      </div>
    </AppShell>
  );
}
