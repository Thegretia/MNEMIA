import { useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../../api/client";
import { isNotImplemented, memoiresApi, type MemoireProche } from "../../api/memoires";
import { AppShell } from "../../components/AppShell";
import { IconBooks, IconCheck, IconFileX, IconScan, IconSearch, IconUpload } from "../../components/Icon";
import s from "../../components/fiche/fiche.module.css";
import { StatusAlert, type AlertKind } from "../../components/StatusAlert";
import { formaterTaille } from "../../utils/fiche";
import { controlerPageRecherche, EXTENSIONS_PAGE } from "../../utils/recherchePage";
import r from "./RechercheParPage.module.css";

type Etat =
  | { etat: "vide" }
  | { etat: "envoi" }
  | { etat: "resultat"; memoire: MemoireProche | null; proches: MemoireProche[] }
  | { etat: "alerte"; kind: AlertKind; message: string };

const listeOuVide = (noms: string[]) => (noms.length ? noms.join(", ") : "Non renseigné");

/** Interface 7 « Recherche par page » : dépôt d'une page, mémoire correspondant, travaux proches. */
export default function RechercheParPage({ embedded = false }: { embedded?: boolean }) {
  const [fichier, setFichier] = useState<File | null>(null);
  const [etat, setEtat] = useState<Etat>({ etat: "vide" });
  const [survol, setSurvol] = useState(false);
  const entree = useRef<HTMLInputElement>(null);

  const apercu = useMemo(
    () => (fichier?.type.startsWith("image/") ? URL.createObjectURL(fichier) : null),
    [fichier],
  );

  useEffect(() => {
    if (!apercu) return;
    return () => URL.revokeObjectURL(apercu);
  }, [apercu]);

  async function rechercher(page: File) {
    setFichier(page);
    setEtat({ etat: "envoi" });
    try {
      const resultat = await memoiresApi.rechercherParPage(page);
      setEtat({ etat: "resultat", memoire: resultat.memoire, proches: resultat.travaux_proches });
    } catch (err) {
      if (isNotImplemented(err)) {
        setEtat({ etat: "alerte", kind: "warn", message: "La recherche par page n'est pas encore disponible côté serveur. Aucune recherche n'a été lancée." });
      } else if (err instanceof ApiError && err.code === "page_illisible") {
        setEtat({ etat: "alerte", kind: "warn", message: "Page illisible. Reprenez la photo avec plus de lumière, ou déposez le PDF de la page." });
      } else {
        setEtat({ etat: "alerte", kind: "error", message: err instanceof ApiError ? err.message : "La recherche a échoué. Réessayez dans un instant." });
      }
    }
  }

  function choisir(liste: FileList | null) {
    const page = liste?.[0];
    const erreur = controlerPageRecherche(page);
    if (erreur || !page) {
      setFichier(null);
      setEtat({ etat: "alerte", kind: "error", message: erreur ?? "Choisissez un fichier." });
      return;
    }
    void rechercher(page);
  }

  function surDragOver(e: DragEvent<HTMLElement>) {
    e.preventDefault();
    setSurvol(true);
  }

  function surDragLeave(e: DragEvent<HTMLElement>) {
    if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setSurvol(false);
  }

  function surDrop(e: DragEvent<HTMLElement>) {
    e.preventDefault();
    setSurvol(false);
    choisir(e.dataTransfer.files);
  }

  const contenu = (
      <div className={r.page}>
        <p className={r.intro}>
          Déposez la photo ou le PDF d'une page. MNEMIA affiche le mémoire correspondant, puis les travaux proches.
        </p>

        <div className={r.colonnes}>
          <section
            aria-labelledby="titre-depot"
            className={`${r.depot} ${survol ? r.depotActif : ""}`}
            onDragOver={surDragOver}
            onDragLeave={surDragLeave}
            onDrop={surDrop}
          >
            <div className={r.icone} aria-hidden="true"><IconUpload size={20} /></div>
            <h2 id="titre-depot" className={r.titreDepot}>Déposez une image ou le PDF d'une page</h2>
            <p className={r.secondaire}>JPG, PNG ou PDF, 50 Mo maximum.</p>
            <button type="button" className={r.bouton} onClick={() => entree.current?.click()}>
              Choisir un fichier
            </button>
            <input
              ref={entree}
              type="file"
              accept={EXTENSIONS_PAGE}
              aria-label="Choisir une page"
              className={r.masque}
              tabIndex={-1}
              aria-hidden="true"
              onChange={(e) => {
                choisir(e.target.files);
                e.target.value = "";
              }}
            />

            {fichier && (
              <div className={r.fichierCharge}>
                {apercu && <img className={r.apercu} src={apercu} alt="Page déposée pour la recherche" />}
                <p className={r.nomFichier}>
                  <IconCheck size={16} aria-hidden="true" />
                  {fichier.name} · {formaterTaille(fichier.size)}
                </p>
                <p className={r.note}>Ce fichier sert uniquement à la recherche. Il n'est pas ajouté au catalogue.</p>
              </div>
            )}
          </section>

          <section className={r.resultat} aria-label="Résultats de la recherche" aria-live="polite">
            {etat.etat === "vide" && (
              <div className={r.vide}>
                <IconScan size={28} aria-hidden="true" />
                <p>Les résultats s'afficheront ici.</p>
              </div>
            )}

            {etat.etat === "envoi" && (
              <div className={r.squelette} role="status">Lecture de la page en cours…</div>
            )}

            {etat.etat === "alerte" && <StatusAlert kind={etat.kind}>{etat.message}</StatusAlert>}

            {etat.etat === "resultat" && !etat.memoire && (
              <div className={r.vide}>
                <IconFileX size={28} aria-hidden="true" />
                <p><strong>Aucun mémoire trouvé.</strong></p>
                <p>Essayez une recherche par mots.</p>
                <Link to="/catalogue" className={r.bouton}>
                  <IconSearch size={16} aria-hidden="true" /> Rechercher par mots
                </Link>
              </div>
            )}

            {etat.etat === "resultat" && etat.memoire && (
              <>
                <article className={r.carte} aria-labelledby="memoire-correspondant">
                  <span className={`${s.pastille} ${s.pastilleSauge}`}>
                    <IconCheck size={14} aria-hidden="true" /> Mémoire correspondant
                  </span>
                  <h2 id="memoire-correspondant" className={r.theme}>{etat.memoire.theme}</h2>
                  <p className={r.meta}>
                    {listeOuVide(etat.memoire.auteurs)} · {etat.memoire.annee ?? "Année inconnue"} · {etat.memoire.filiere?.affichage ?? "Filière inconnue"}
                  </p>
                  <p className={r.meta}>Encadrant : {listeOuVide(etat.memoire.encadrants)}</p>
                  <div className={r.actions}>
                    <Link to={`/memoires/${etat.memoire.id}`} state={{ retour: "/catalogue?mode=page" }} className={`${r.bouton} ${r.boutonPrincipal}`}>
                      Ouvrir la fiche
                    </Link>
                    <Link to={`/memoires/${etat.memoire.id}/lecture`} className={r.bouton}>
                      <IconBooks size={16} aria-hidden="true" /> Lire le PDF
                    </Link>
                  </div>
                </article>

                {etat.proches.length > 0 && (
                  <section aria-labelledby="titre-proches">
                    <h2 id="titre-proches" className={r.titreSection}>Travaux proches</h2>
                    <ul className={r.liste}>
                      {etat.proches.map((proche) => (
                        <li key={proche.id} className={r.ligneProche}>
                          <p className={r.theme}>{proche.theme}</p>
                          <p className={r.meta}>
                            {listeOuVide(proche.auteurs)} · {proche.annee ?? "Année inconnue"}
                          </p>
                          <Link to={`/memoires/${proche.id}`} state={{ retour: "/catalogue?mode=page" }} className={r.lienProche}>Ouvrir la fiche</Link>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}
              </>
            )}
          </section>
        </div>
      </div>
  );
  return embedded ? contenu : <AppShell title="Recherche par page">{contenu}</AppShell>;
}
