import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import { isNotImplemented, memoiresApi, type Memoire } from "../../api/memoires";
import { AppShell } from "../../components/AppShell";
import { IconBack, IconBooks } from "../../components/Icon";
import { PastilleAcces, PastilleStatut } from "../../components/fiche/Pastilles";
import { StatusAlert, type AlertKind } from "../../components/StatusAlert";
import { formaterDate, formaterTaille } from "../../utils/fiche";
import r from "./FicheMemoire.module.css";

type Chargement =
  | { etat: "chargement" }
  | { etat: "pret"; memoire: Memoire }
  | { etat: "alerte"; kind: AlertKind; message: string };

const listeOuVide = (noms: string[]) => (noms.length ? noms.join(", ") : "Non renseigné");

/**
 * Le serveur décide : la fiche n'a de PDF lisible que si la vérification des droits (GET …/pdf) a réussi.
 * Le personnel lit ainsi les mémoires confidentiels, et un embargo expiré ne bloque plus la lecture.
 */
const pdfLisible = (memoire: Memoire) => memoire.pdf.taille_octets > 0;

function embargoEnCours(memoire: Memoire): boolean {
  if (memoire.acces !== "embargo") return false;
  if (!memoire.embargo_until) return true;
  return memoire.embargo_until >= new Date().toISOString().slice(0, 10);
}

function raisonRestriction(memoire: Memoire): string {
  if (memoire.acces === "confidentiel") {
    return "ce mémoire est confidentiel. Sa lecture est réservée aux personnes autorisées.";
  }
  if (embargoEnCours(memoire)) {
    const jusquau = memoire.embargo_until ? ` jusqu'au ${formaterDate(memoire.embargo_until)}` : "";
    return `ce mémoire est sous embargo${jusquau}.`;
  }
  return "aucun PDF n'est disponible pour ce mémoire.";
}

/** Interface 8 « Fiche mémoire » : métadonnées, résumé et accès au PDF. */
export default function FicheMemoire() {
  const { id = "" } = useParams();
  const [chargement, setChargement] = useState<Chargement>({ etat: "chargement" });

  useEffect(() => {
    let actif = true;
    memoiresApi
      .lireMemoire(id)
      .then((memoire) => {
        if (actif) setChargement({ etat: "pret", memoire });
      })
      .catch((err: unknown) => {
        if (!actif) return;
        setChargement(
          isNotImplemented(err)
            ? { etat: "alerte", kind: "warn", message: "La fiche n'est pas encore disponible côté serveur." }
            : {
                etat: "alerte",
                kind: "error",
                message: err instanceof ApiError ? err.message : "La fiche n'a pas pu être chargée. Réessayez dans un instant.",
              },
        );
      });
    return () => {
      actif = false;
    };
  }, [id]);

  // La page d'origine (catalogue ou recherche par page) passe dans l'état de navigation ; à défaut, le catalogue.
  const { state } = useLocation() as { state: { retour?: unknown } | null };
  const retour = typeof state?.retour === "string" && state.retour.startsWith("/catalogue") ? state.retour : "/catalogue";

  return (
    <AppShell title="Fiche mémoire">
      <div className={r.page}>
        <Link to={retour} className={r.retour}>
          <IconBack size={16} aria-hidden="true" /> Retour aux résultats
        </Link>

        {chargement.etat === "chargement" && (
          <div className={r.squelette} role="status">Chargement de la fiche…</div>
        )}

        {chargement.etat === "alerte" && <StatusAlert kind={chargement.kind}>{chargement.message}</StatusAlert>}

        {chargement.etat === "pret" && <FicheDetaillee memoire={chargement.memoire} />}
      </div>
    </AppShell>
  );
}

function FicheDetaillee({ memoire }: { memoire: Memoire }) {
  const lisible = pdfLisible(memoire);

  return (
    <>
      <header className={r.entete}>
        <div className={r.pastilles}>
          <PastilleStatut statut={memoire.status} />
          <PastilleAcces acces={memoire.acces} jusquau={memoire.embargo_until} />
        </div>
        <h2 className={r.titre}>{memoire.theme}</h2>
      </header>

      <div className={r.grille}>
        <section className={r.carte} aria-labelledby="infos-memoire">
          <h3 id="infos-memoire" className={r.titreCarte}>Informations</h3>
          <dl className={r.definitions}>
            <dt>Auteurs</dt>
            <dd>{listeOuVide(memoire.auteurs)}</dd>
            <dt>Encadrants</dt>
            <dd>{listeOuVide(memoire.encadrants)}</dd>
            <dt>Année</dt>
            <dd>{memoire.annee ?? "Non renseignée"}</dd>
            <dt>Filière</dt>
            <dd>{memoire.filiere?.libelle ?? "Non renseignée"}</dd>
          </dl>

          <h3 className={r.titreCarte}>Résumé</h3>
          <p className={r.resume}>{memoire.resume || "Aucun résumé disponible."}</p>
        </section>

        <aside className={r.carte} aria-labelledby="document-memoire">
          <h3 id="document-memoire" className={r.titreCarte}>Document PDF</h3>
          <p className={r.nomFichier}>{memoire.pdf.nom}</p>
          {lisible && (
            <p className={r.meta}>
              {memoire.pdf.pages > 0 && `${memoire.pdf.pages} pages · `}{formaterTaille(memoire.pdf.taille_octets)}
            </p>
          )}

          {lisible ? (
            <Link to={`/memoires/${memoire.id}/lecture`} className={`${r.bouton} ${r.boutonPrincipal}`}>
              <IconBooks size={16} aria-hidden="true" /> Lire le PDF
            </Link>
          ) : (
            <StatusAlert kind="warn">Lecture indisponible : {raisonRestriction(memoire)}</StatusAlert>
          )}
        </aside>
      </div>
    </>
  );
}
