import React from 'react';
import '../../styles/auth.css'
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import AuthLayout from "../../components/Auth/AuthLayout";
import { AlertIcon, ArrowLeftIcon, CheckIcon, ClockIcon } from "../../components/Auth/Icons";
import { confirmEmail } from "../../services/authApi";

const ERRORS = {
  expired: { label: "Lien expiré", title: "Ce lien a expiré", text: "Le lien de confirmation n'est plus valide. Refaites votre inscription pour recevoir un nouveau lien." },
  used: { label: "Lien déjà utilisé", title: "Adresse déjà confirmée", text: "Ce lien a déjà été utilisé. Vous pourrez vous connecter dès que l'administration aura validé votre inscription." },
  invalid: { label: "Lien invalide", title: "Ce lien n'est pas valide", text: "Vérifiez que vous avez ouvert l'adresse complète reçue par e-mail." },
  network: { label: "Connexion perdue", title: "Vérification impossible", text: "MNEMIA n'a pas pu joindre le serveur. Vérifiez votre connexion puis réessayez." },
};
const PROFILS = { etudiant: "Étudiant", enseignant: "Enseignant" };

export default function ConfirmEmailPage() {
  const [params] = useSearchParams();
  const tokenRef = useRef(params.get("token"));
  const [status, setStatus] = useState(tokenRef.current ? "loading" : "invalid");
  const [info, setInfo] = useState({});
  const started = useRef(false);

  const run = useCallback(async () => {
    setStatus("loading");
    try {
      const data = await confirmEmail(tokenRef.current);
      setInfo(data || {});
      setStatus("success");
    } catch (e) {
      const map = { TOKEN_EXPIRED: "expired", TOKEN_USED: "used", TOKEN_INVALID: "invalid" };
      setStatus(map[e.code] || "network");
    }
  }, []);

  useEffect(() => {
    if (started.current || !tokenRef.current) return;
    started.current = true;
    window.history.replaceState(null, "", window.location.pathname);
    run();
  }, [run]);

  const profil = PROFILS[info.profil] || info.profil;
  const err = ERRORS[status];

  return (
    <AuthLayout variant="banner">
      <section className="card" aria-labelledby="t" aria-live="polite">
        {status === "loading" && (
          <>
            <h1 id="t" className="title">Confirmation de l'adresse</h1>
            <p className="text" role="status">Vérification de votre lien en cours…</p>
          </>
        )}

        {status === "success" && (
          <>
            <div className="tile tile--wait"><ClockIcon /></div>
            <p className="eyebrow eyebrow--wait">Compte en attente</p>
            <h1 id="t" className="title">Votre compte n'est pas encore validé</h1>
            <p className="text">Votre adresse e-mail est confirmée. La connexion reste impossible tant qu'un administrateur n'a pas validé votre inscription.</p>
            <ol className="steps" aria-label="Avancement de l'inscription">
              <li>
                <span className="dot dot--done"><CheckIcon /></span>
                <div><strong>Inscription envoyée</strong>
                  <span className="sub">{[profil, info.email].filter(Boolean).join(" · ") || "Votre demande a été enregistrée."}</span></div>
              </li>
              <li>
                <span className="dot dot--done"><CheckIcon /></span>
                <div><strong>Adresse confirmée</strong><span className="sub">Le lien reçu par e-mail a bien été utilisé.</span></div>
              </li>
              <li>
                <span className="dot dot--wait"><ClockIcon size={16} /></span>
                <div><strong>Validation par l'administration</strong><span className="sub">En attente. Un e-mail vous préviendra.</span></div>
              </li>
            </ol>
            <Link className="btn btn--outline" to="/connexion"><ArrowLeftIcon />Retour à la connexion</Link>
          </>
        )}

        {err && (
          <>
            <div className="tile tile--error"><AlertIcon /></div>
            <p className="eyebrow eyebrow--error">{err.label}</p>
            <h1 id="t" className="title">{err.title}</h1>
            <p className="text" role="alert">{err.text}</p>
            <div className="actions">
              {status === "network" && tokenRef.current && <button className="btn" onClick={run}>Réessayer</button>}
              {(status === "expired" || status === "invalid") && <Link className="btn" to="/inscription">Refaire l'inscription</Link>}
              <Link className="btn btn--outline" to="/connexion"><ArrowLeftIcon />Retour à la connexion</Link>
            </div>
          </>
        )}
      </section>
    </AuthLayout>
  );
}




