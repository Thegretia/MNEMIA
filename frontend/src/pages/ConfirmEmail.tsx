import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { authApi, type Profile } from "../api/auth";
import { ApiError } from "../api/client";
import { Field } from "../components/Field";
import { IconAlert, IconBack, IconLoader, IconMail } from "../components/Icon";
import { PlainLayout } from "../components/PublicLayout";
import { Steps, profileLabel } from "../components/Steps";

type State =
  | { s: "loading" }
  | { s: "ok"; email: string; profile: Profile; status: string }
  | { s: "error"; code: string; message: string };

export default function ConfirmEmail() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [state, setState] = useState<State>({ s: "loading" });
  const done = useRef(false);

  useEffect(() => {
    if (done.current) return; // évite le double appel du mode strict
    done.current = true;
    // Le jeton ne doit pas rester dans la barre d'adresse (historique, partage de lien, en-tête Referer).
    if (token) window.history.replaceState(null, "", window.location.pathname);
    if (!token) return setState({ s: "error", code: "token_invalid", message: "Ce lien de confirmation n'est pas valide." });
    authApi.confirm(token)
      .then((r) => setState({ s: "ok", ...r }))
      .catch((e) => setState({ s: "error", code: e instanceof ApiError ? e.code : "network", message: e instanceof Error ? e.message : "Erreur" }));
  }, [token]);

  return (
    <PlainLayout>
      <section className="card">
        {state.s === "loading" && <p className="card__lead" role="status"><IconLoader className="spin" size={18} /> Vérification du lien…</p>}

        {state.s === "ok" && (
          <>
            <div className="icon-tile"><IconMail size={26} /></div>
            <h1>Adresse confirmée</h1>
            <p className="card__lead">
              {state.status === "active"
                ? "Merci. Votre compte est déjà validé : vous pouvez vous connecter."
                : "Merci. Votre compte est maintenant en attente de validation par l'administration."}
            </p>
            <Steps items={[
              { title: "Demande d'inscription envoyée", detail: `${profileLabel(state.profile)} · ${state.email}`, done: true },
              { title: "Adresse électronique confirmée", detail: "Le lien de confirmation a bien été utilisé.", done: true },
              { title: "Validation du compte", detail: state.status === "active" ? "Compte validé." : "En attente. Vous recevrez un e-mail dès que votre compte sera validé.", done: state.status === "active" },
            ]} />
            <Link to="/connexion" className="btn btn--outline"><IconBack size={19} /> Retour à la connexion</Link>
          </>
        )}

        {state.s === "error" && <ConfirmError code={state.code} message={state.message} />}
      </section>
    </PlainLayout>
  );
}

function ConfirmError({ code, message }: { code: string; message: string }) {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  return (
    <>
      <div className="icon-tile icon-tile--danger"><IconAlert size={26} /></div>
      <h1 style={{ fontSize: 24 }}>{code === "token_expired" ? "Lien expiré" : "Lien invalide"}</h1>
      <p className="card__lead">{message}</p>
      {code === "token_expired" && (
        <form className="form" onSubmit={async (e) => { e.preventDefault(); await authApi.resend(email).catch(() => {}); setSent(true); }}>
          {sent ? <div className="alert alert--ok" role="status">Si un compte en attente existe pour cette adresse, un nouveau lien vient d'être envoyé.</div> : (
            <>
              <Field label="Adresse électronique" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
              <button className="btn btn--primary">Renvoyer le lien</button>
            </>
          )}
        </form>
      )}
      <div style={{ marginTop: 18 }}><Link to="/connexion" className="btn btn--outline"><IconBack size={19} /> Retour à la connexion</Link></div>
    </>
  );
}
