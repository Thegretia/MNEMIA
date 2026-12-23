import { Archive, ArchiveRestore, Eye, EyeOff, FileText, Loader2, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import {
  isNotImplemented, memoiresApi, type AccesMemoire, type ActionStatut, type Filiere, type Memoire,
} from "../../api/memoires";
import { useAuth } from "../../auth/AuthContext";
import { AppShell } from "../../components/AppShell";
import { ChampsFiche } from "../../components/fiche/ChampsFiche";
import { ChoixAcces } from "../../components/fiche/ChoixAcces";
import { Dialogue } from "../../components/fiche/Dialogue";
import { PastilleAcces, PastilleStatut } from "../../components/fiche/Pastilles";
import s from "../../components/fiche/fiche.module.css";
import { StatusAlert, type AlertKind } from "../../components/StatusAlert";
import {
  CHAMPS_FICHE, FICHE_VIDE, controlerPdf, erreurEmbargo, erreursFiche, formaterDate, formaterTaille, memeValeur,
  versFiche, versValeurs, type Erreurs, type ValeursFiche,
} from "../../utils/fiche";
import m from "./ModificationMemoire.module.css";

const LISTE = "/memoires";

const ACTIONS_STATUT: Record<ActionStatut, { titre: string; texte: string; bouton: string; succes: string; danger?: boolean }> = {
  depublier: {
    titre: "Dépublier ce mémoire ?",
    texte: "Il disparaîtra du catalogue des étudiants et des enseignants. Vous pourrez le republier à tout moment.",
    bouton: "Dépublier",
    succes: "Mémoire dépublié : il n'apparaît plus dans le catalogue.",
  },
  republier: {
    titre: "Republier ce mémoire ?",
    texte: "Il sera de nouveau visible dans le catalogue, selon son niveau d'accès.",
    bouton: "Republier",
    succes: "Mémoire republié.",
  },
  archiver: {
    titre: "Archiver ce mémoire ?",
    texte: "Il sera retiré du catalogue et ne pourra plus être modifié. Seul l'administrateur peut le restaurer.",
    bouton: "Archiver",
    succes: "Mémoire archivé.",
    danger: true,
  },
  restaurer: {
    titre: "Restaurer ce mémoire ?",
    texte: "Il redeviendra modifiable, à l'état dépublié. Republiez-le pour le rendre visible dans le catalogue.",
    bouton: "Restaurer",
    succes: "Mémoire restauré, à l'état dépublié.",
  },
};

type Chargement = { etat: "chargement" } | { etat: "indisponible"; message: string } | { etat: "erreur"; statut: number; message: string } | { etat: "pret" };
type Retour = { kind: AlertKind; text: string } | null;
type EnCours = "fiche" | "pdf" | "acces" | "statut" | null;

const messageDe = (err: unknown, defaut: string) => (err instanceof ApiError ? err.message : defaut);
const retourErreur = (err: unknown, defaut: string): Retour => ({ kind: isNotImplemented(err) ? "warn" : "error", text: messageDe(err, defaut) });

/**
 * Interface 16 « Modification d'un mémoire » (personnel administratif et administrateur).
 * Restaurer un mémoire archivé est réservé à l'administrateur : le serveur DOIT refaire ce contrôle.
 */
export default function ModificationMemoire() {
  const { id = "" } = useParams();
  const { user } = useAuth();
  const estAdmin = !!user?.roles.includes("admin");

  const [chargement, setChargement] = useState<Chargement>({ etat: "chargement" });
  const [doublonAConfirmer, setDoublonAConfirmer] = useState(false);
  const [memoire, setMemoire] = useState<Memoire | null>(null);
  const [filieres, setFilieres] = useState<Filiere[]>([]);

  const [initial, setInitial] = useState<ValeursFiche>(FICHE_VIDE);
  const [valeurs, setValeurs] = useState<ValeursFiche>(FICHE_VIDE);
  const [erreurs, setErreurs] = useState<Erreurs>({});
  const [retourFiche, setRetourFiche] = useState<Retour>(null);

  const [nouveauPdf, setNouveauPdf] = useState<File | null>(null);
  const [retourPdf, setRetourPdf] = useState<Retour>(null);
  const entreePdf = useRef<HTMLInputElement>(null);

  const [acces, setAcces] = useState<AccesMemoire>({ acces: "normal", embargo_until: null });
  const [erreurAcces, setErreurAcces] = useState<string | null>(null);
  const [retourAcces, setRetourAcces] = useState<Retour>(null);

  const [actionStatut, setActionStatut] = useState<ActionStatut | null>(null);
  const [retourStatut, setRetourStatut] = useState<Retour>(null);
  const [enCours, setEnCours] = useState<EnCours>(null);

  const appliquerFiche = useCallback((d: Memoire) => {
    setMemoire(d);
    const v = versValeurs(d);
    setInitial(v);
    setValeurs(v);
    setErreurs({});
  }, []);

  const charger = useCallback(async () => {
    setChargement({ etat: "chargement" });
    try {
      const [refs, d] = await Promise.all([memoiresApi.references(), memoiresApi.lireMemoire(id)]);
      setFilieres(refs.filieres);
      appliquerFiche(d);
      setAcces({ acces: d.acces, embargo_until: d.embargo_until });
      setErreurAcces(null);
      setChargement({ etat: "pret" });
    } catch (err) {
      if (isNotImplemented(err)) setChargement({ etat: "indisponible", message: messageDe(err, "") });
      else setChargement({ etat: "erreur", statut: err instanceof ApiError ? err.status : 0, message: messageDe(err, "Impossible de charger le mémoire.") });
    }
  }, [id, appliquerFiche]);

  useEffect(() => { void charger(); }, [charger]);

  const ficheModifiee = CHAMPS_FICHE.some((c) => !memeValeur(valeurs[c], initial[c]));
  const accesModifie = !!memoire
    && (acces.acces !== memoire.acces || (acces.acces === "embargo" && acces.embargo_until !== memoire.embargo_until));

  useEffect(() => {
    if (!ficheModifiee && !accesModifie) return;
    const avertir = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", avertir);
    return () => window.removeEventListener("beforeunload", avertir);
  }, [ficheModifiee, accesModifie]);

  /* ---------- Actions ---------- */

  async function enregistrerFiche(e: FormEvent) {
    e.preventDefault();
    const f = versFiche(valeurs);
    const err = erreursFiche(f, { complete: true });
    if (Object.keys(err).length) {
      setErreurs(err);
      const premier = CHAMPS_FICHE.find((c) => err[c]);
      requestAnimationFrame(() => document.getElementById(`modif-${premier}`)?.focus());
      setRetourFiche({ kind: "error", text: "Certains champs sont à compléter ou à corriger." });
      return;
    }
    setEnCours("fiche");
    setRetourFiche(null);
    try {
      appliquerFiche(await memoiresApi.modifierFiche(id, f));
      setRetourFiche({ kind: "ok", text: "Modifications enregistrées." });
    } catch (er) {
      if (er instanceof ApiError && er.detail.fields) setErreurs(er.detail.fields as Erreurs);
      setRetourFiche(retourErreur(er, "Les modifications n'ont pas pu être enregistrées."));
    } finally {
      setEnCours(null);
    }
  }

  function choisirPdf(fichier: File | undefined) {
    const erreur = controlerPdf(fichier);
    if (erreur || !fichier) { setRetourPdf({ kind: "error", text: erreur ?? "Choisissez un fichier." }); return; }
    setRetourPdf(null);
    setNouveauPdf(fichier);
  }

  async function remplacerPdf() {
    if (!nouveauPdf) return;
    setEnCours("pdf");
    try {
      const d = await memoiresApi.remplacerPdf(id, nouveauPdf);
      setMemoire((a) => (a ? { ...a, pdf: d.pdf } : d));
      setRetourPdf({ kind: "ok", text: "PDF remplacé. L'ancienne version reste tracée." });
    } catch (er) {
      setRetourPdf(retourErreur(er, "Le PDF n'a pas pu être remplacé."));
    } finally {
      setNouveauPdf(null);
      setEnCours(null);
    }
  }

  async function enregistrerAcces() {
    const erreur = erreurEmbargo(acces.acces, acces.embargo_until);
    if (erreur) {
      setErreurAcces(erreur);
      requestAnimationFrame(() => document.getElementById("acces-date")?.focus());
      return;
    }
    setEnCours("acces");
    setRetourAcces(null);
    try {
      const d = await memoiresApi.modifierAcces(id, acces);
      setMemoire((a) => (a ? { ...a, acces: d.acces, embargo_until: d.embargo_until } : d));
      setAcces({ acces: d.acces, embargo_until: d.embargo_until });
      setRetourAcces({ kind: "ok", text: "Accès mis à jour." });
    } catch (er) {
      const champ = er instanceof ApiError ? er.detail.fields?.embargo_until : undefined;
      if (champ) setErreurAcces(champ);
      else setRetourAcces(retourErreur(er, "L'accès n'a pas pu être modifié."));
    } finally {
      setEnCours(null);
    }
  }

  async function changerStatut(action: ActionStatut | null = actionStatut, confirmerDoublon = false) {
    if (!action) return;
    setEnCours("statut");
    setRetourStatut(null);
    try {
      const d = await memoiresApi.changerStatut(id, action, confirmerDoublon);
      setMemoire((a) => (a ? { ...a, status: d.status } : d));
      setRetourStatut({ kind: "ok", text: ACTIONS_STATUT[action].succes });
      setDoublonAConfirmer(false);
      setActionStatut(null);
    } catch (er) {
      if (action === "republier" && er instanceof ApiError && er.code === "doublon_probable") {
        // Un mémoire proche existe : on demande une confirmation explicite avant de republier.
        setDoublonAConfirmer(true);
        setActionStatut(null);
        return;
      }
      setRetourStatut(retourErreur(er, "L'action n'a pas pu être effectuée."));
      setActionStatut(null);
    } finally {
      setEnCours(null);
    }
  }

  /* ---------- Rendu ---------- */

  const entete = (
    <>
      <p className={s.fil}><Link to={LISTE}>Mémoires</Link> / Modifier</p>
    </>
  );

  if (chargement.etat === "indisponible" || chargement.etat === "erreur") {
    const introuvable = chargement.etat === "erreur" && chargement.statut === 404;
    return (
      <AppShell title="Modifier un mémoire">
        <div className={s.page}>
          {entete}
          <h2 className={s.titre}>{introuvable ? "Mémoire introuvable" : "Modifier un mémoire"}</h2>
          <div className={m.bloc}>
            <StatusAlert kind={chargement.etat === "indisponible" ? "warn" : "error"}>{chargement.message}</StatusAlert>
          </div>
          <div className={`${s.actions} ${m.actionsGauche}`}>
            <Link to={LISTE} className={`${s.btn} ${s.btnContour}`}>Retour aux mémoires</Link>
            {chargement.etat === "erreur" && !introuvable && (
              <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => void charger()}>Réessayer</button>
            )}
          </div>
        </div>
      </AppShell>
    );
  }

  if (chargement.etat === "chargement" || !memoire) {
    return (
      <AppShell title="Modifier un mémoire">
        <div className={s.page} aria-busy>
          {entete}
          <h2 className={s.titre}>Modifier un mémoire</h2>
          <div className={m.grille}>
            <div className={`${s.squelette} ${m.squeletteFiche}`} />
            <div className={m.cote}>
              <div className={`${s.squelette} ${m.squeletteCarte}`} />
              <div className={`${s.squelette} ${m.squeletteCarte}`} />
            </div>
          </div>
        </div>
      </AppShell>
    );
  }

  const archive = memoire.status === "archive";
  // Le serveur refuse de modifier une fiche publiée (409) : il faut la dépublier d'abord.
  const fichePubliee = memoire.status === "publie";
  const occupe = enCours !== null;
  const action = actionStatut ? ACTIONS_STATUT[actionStatut] : null;

  return (
    <AppShell title="Modifier un mémoire">
      <div className={s.page}>
        {entete}
        <div className={s.entete}>
          <h2 className={s.titre}>Modifier un mémoire</h2>
          <div className={s.pastilles}>
            <PastilleStatut statut={memoire.status} />
            <PastilleAcces acces={memoire.acces} jusquau={memoire.embargo_until} />
          </div>
        </div>

        {archive && (
          <div className={m.bloc}>
            <StatusAlert kind="warn">
              Ce mémoire est archivé : il est retiré du catalogue et ne peut pas être modifié.
              {estAdmin ? " Restaurez-le pour le modifier." : " Seul l'administrateur peut le restaurer."}
            </StatusAlert>
          </div>
        )}

        <div className={m.grille}>
          <form className={s.carte} onSubmit={(e) => void enregistrerFiche(e)} aria-labelledby="titre-fiche" noValidate>
            <h2 id="titre-fiche" className={s.carteTitre}>Fiche</h2>
            {fichePubliee && (
              <div className={m.retour}>
                <StatusAlert kind="warn">Cette fiche est publiée : dépubliez-la pour modifier ses informations, puis republiez-la.</StatusAlert>
              </div>
            )}
            <ChampsFiche
              prefixe="modif" valeurs={valeurs} erreurs={erreurs} filieres={filieres} disabled={archive || fichePubliee || enCours === "fiche"}
              onChange={(cle, v) => {
                setValeurs((old) => ({ ...old, [cle]: v }));
                setErreurs((e) => ({ ...e, [cle]: undefined }));
                setRetourFiche(null);
              }}
            />
            {retourFiche && <div className={m.retour}><StatusAlert kind={retourFiche.kind}>{retourFiche.text}</StatusAlert></div>}
            {!archive && !fichePubliee && (
              <div className={s.actions}>
                <button type="button" className={`${s.btn} ${s.btnContour}`} disabled={!ficheModifiee || occupe}
                  onClick={() => { setValeurs(initial); setErreurs({}); setRetourFiche(null); }}>
                  Annuler
                </button>
                <button type="submit" className={`${s.btn} ${s.btnPrincipal}`} disabled={!ficheModifiee || occupe}>
                  {enCours === "fiche" && <Loader2 size={18} className={s.tourne} aria-hidden />}
                  Enregistrer les modifications
                </button>
              </div>
            )}
          </form>

          <div className={m.cote}>
            <section className={s.carte} aria-labelledby="titre-pdf">
              <h2 id="titre-pdf" className={s.carteTitre}>Document PDF</h2>
              <div className={m.fichier}>
                <FileText size={22} aria-hidden className={m.fichierIcone} />
                <div className={m.fichierTexte}>
                  <span className={m.fichierNom}>{memoire.pdf.nom}</span>
                  <span className={m.fichierMeta}>{memoire.pdf.pages} pages · {formaterTaille(memoire.pdf.taille_octets)}</span>
                </div>
              </div>
              <input ref={entreePdf} type="file" accept="application/pdf,.pdf" hidden data-testid="modif-pdf"
                onChange={(e) => { choisirPdf(e.target.files?.[0]); e.target.value = ""; }} />
              <button type="button" className={`${s.btn} ${s.btnContour} ${s.btnLarge} ${m.espace}`}
                onClick={() => entreePdf.current?.click()} disabled={archive || occupe}>
                {enCours === "pdf" ? <Loader2 size={18} className={s.tourne} aria-hidden /> : <RefreshCw size={18} aria-hidden />}
                Remplacer le PDF
              </button>
              {retourPdf && <div className={m.retour}><StatusAlert kind={retourPdf.kind}>{retourPdf.text}</StatusAlert></div>}
              <p className={s.note}>L'ancienne version reste tracée. PDF uniquement, 50 Mo maximum.</p>
            </section>

            <section className={s.carte} aria-labelledby="titre-acces">
              <h2 id="titre-acces" className={s.carteTitre}>Accès</h2>
              <ChoixAcces nom="acces" valeur={acces} erreurDate={erreurAcces} disabled={archive || enCours === "acces"}
                onChange={(a) => { setAcces(a); setErreurAcces(null); setRetourAcces(null); }} />
              {retourAcces && <div className={m.retour}><StatusAlert kind={retourAcces.kind}>{retourAcces.text}</StatusAlert></div>}
              {accesModifie && (
                <div className={s.actions}>
                  <button type="button" className={`${s.btn} ${s.btnContour}`} disabled={occupe}
                    onClick={() => { setAcces({ acces: memoire.acces, embargo_until: memoire.embargo_until }); setErreurAcces(null); }}>
                    Annuler
                  </button>
                  <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => void enregistrerAcces()} disabled={occupe}>
                    {enCours === "acces" && <Loader2 size={18} className={s.tourne} aria-hidden />}
                    Appliquer
                  </button>
                </div>
              )}
            </section>

            <section className={s.carte} aria-labelledby="titre-publication">
              <div className={s.carteTitre}>
                <h2 id="titre-publication" className={m.h2}>Publication</h2>
                <PastilleStatut statut={memoire.status} />
              </div>
              <div className={m.boutons}>
                {memoire.status === "publie" && (
                  <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setActionStatut("depublier")} disabled={occupe}>
                    <EyeOff size={18} aria-hidden /> Dépublier
                  </button>
                )}
                {memoire.status === "depublie" && (
                  <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setActionStatut("republier")} disabled={occupe}>
                    <Eye size={18} aria-hidden /> Republier
                  </button>
                )}
                {!archive && (
                  <button type="button" className={`${s.btn} ${s.btnDanger}`} onClick={() => setActionStatut("archiver")} disabled={occupe}>
                    <Archive size={18} aria-hidden /> Archiver
                  </button>
                )}
                {archive && estAdmin && (
                  <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => setActionStatut("restaurer")} disabled={occupe}>
                    <ArchiveRestore size={18} aria-hidden /> Restaurer
                  </button>
                )}
              </div>
              {retourStatut && <div className={m.retour}><StatusAlert kind={retourStatut.kind}>{retourStatut.text}</StatusAlert></div>}
              <p className={s.note}>
                {archive
                  ? estAdmin ? "La restauration remet le mémoire à l'état dépublié." : "Seul l'administrateur peut restaurer un mémoire archivé."
                  : "L'archivage retire le mémoire du catalogue. L'administrateur peut le restaurer."}
              </p>
              {memoire.acces === "embargo" && memoire.status === "publie" && (
                <p className={s.note}>Publié, mais ni lisible ni interrogeable avant le {formaterDate(memoire.embargo_until)}.</p>
              )}
            </section>
          </div>
        </div>

        <Dialogue ouvert={!!nouveauPdf} onFermer={() => setNouveauPdf(null)} titre="Remplacer le PDF ?">
          <p className={s.dialogueTexte}>
            <strong>{memoire.pdf.nom}</strong> sera remplacé par <strong>{nouveauPdf?.name}</strong>
            {nouveauPdf ? ` (${formaterTaille(nouveauPdf.size)})` : ""}. L'ancienne version reste tracée.
          </p>
          <div className={s.actions}>
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setNouveauPdf(null)} disabled={occupe}>Annuler</button>
            <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => void remplacerPdf()} disabled={occupe}>
              {enCours === "pdf" && <Loader2 size={18} className={s.tourne} aria-hidden />}
              Remplacer
            </button>
          </div>
        </Dialogue>

        <Dialogue ouvert={!!action} onFermer={() => setActionStatut(null)} titre={action?.titre}>
          <p className={s.dialogueTexte}>{action?.texte}</p>
          <div className={s.actions}>
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setActionStatut(null)} disabled={occupe}>Annuler</button>
            <button type="button" className={`${s.btn} ${action?.danger ? s.btnDangerPlein : s.btnPrincipal}`}
              onClick={() => void changerStatut(actionStatut)} disabled={occupe}>
              {enCours === "statut" && <Loader2 size={18} className={s.tourne} aria-hidden />}
              {action?.bouton}
            </button>
          </div>
        </Dialogue>

        <Dialogue ouvert={doublonAConfirmer} onFermer={() => setDoublonAConfirmer(false)} titre="Republier malgré le doublon probable ?">
          <p className={s.dialogueTexte}>
            Un mémoire proche de celui-ci existe déjà dans le catalogue. Republier ce mémoire créerait un doublon visible des lecteurs.
            Vérifiez les deux fiches avant de confirmer.
          </p>
          <div className={s.actions}>
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDoublonAConfirmer(false)} disabled={occupe}>Annuler</button>
            <button type="button" className={`${s.btn} ${s.btnPrincipal}`}
              onClick={() => void changerStatut("republier", true)} disabled={occupe}>
              {enCours === "statut" && <Loader2 size={18} className={s.tourne} aria-hidden />}
              Republier quand même
            </button>
          </div>
        </Dialogue>
      </div>
    </AppShell>
  );
}
