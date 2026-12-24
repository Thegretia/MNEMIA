import { AlertTriangle, CircleCheck, FileUp, Loader2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import {
  isNotImplemented, memoiresApi, type AccesMemoire, type ChampFiche, type Filiere, type FicheRevue,
  type MemoireProche, type Revue,
} from "../../api/memoires";
import { AppShell } from "../../components/AppShell";
import { ChampsFiche, type EtatsChamps } from "../../components/fiche/ChampsFiche";
import { DateEmbargo } from "../../components/fiche/ChoixAcces";
import { Dialogue } from "../../components/fiche/Dialogue";
import { PageGarde } from "../../components/fiche/PageGarde";
import { ETATS, PastilleStatut, PastilleTraitement } from "../../components/fiche/Pastilles";
import { premierePageEnImage } from "../../components/fiche/apercuPdf";
import s from "../../components/fiche/fiche.module.css";
import { StatusAlert, type AlertKind } from "../../components/StatusAlert";
import {
  CHAMPS_FICHE, FICHE_VIDE, OPTIONS_ACCES, controlerPdf, erreurEmbargo, erreursFiche, formaterTaille, memeValeur,
  versFiche, versValeurs, type Erreurs, type ValeursFiche,
} from "../../utils/fiche";
import r from "./RevueFiche.module.css";

const LIBELLES_ZONES: Partial<Record<ChampFiche, string>> = { theme: "Thème", auteurs: "Auteurs", encadrants: "Encadrants", annee: "Année" };
const ACCES_DEFAUT: AccesMemoire = { acces: "normal", embargo_until: null };
const LISTE = "/memoires";

type Chargement = { etat: "chargement" } | { etat: "indisponible"; message: string } | { etat: "erreur"; erreur: ApiError | null; message: string } | { etat: "pret" };
type Retour = { kind: AlertKind; text: string } | null;
type Fin = { type: "publie"; id: number; theme: string } | { type: "refuse" } | null;
type Action = "brouillon" | "publier" | "refuser" | null;

const messageDe = (err: unknown, defaut: string) => (err instanceof ApiError ? err.message : defaut);

/**
 * Interface 15 « Revue de fiche » (personnel administratif et administrateur).
 * /revue/:id : fiche proposée par la lecture automatique. /revue/nouveau : saisie manuelle complète.
 */
export default function RevueFiche() {
  const { id = "" } = useParams();
  const nouveau = id === "nouveau";
  const navigate = useNavigate();
  const location = useLocation();

  const [chargement, setChargement] = useState<Chargement>({ etat: "chargement" });
  const [revue, setRevue] = useState<Revue | null>(null);
  const [filieres, setFilieres] = useState<Filiere[]>([]);

  const [initial, setInitial] = useState<ValeursFiche>(FICHE_VIDE);
  const [valeurs, setValeurs] = useState<ValeursFiche>(FICHE_VIDE);
  const [accesInitial, setAccesInitial] = useState<AccesMemoire>(ACCES_DEFAUT);
  const [acces, setAcces] = useState<AccesMemoire>(ACCES_DEFAUT);
  const [erreurs, setErreurs] = useState<Erreurs>({});
  const [champActif, setChampActif] = useState<ChampFiche | null>(null);

  const [pdf, setPdf] = useState<File | null>(null);
  const [apercu, setApercu] = useState<{ url: string | null; chargement: boolean }>({ url: null, chargement: false });
  const [erreurPdf, setErreurPdf] = useState<string | null>(null);

  const [action, setAction] = useState<Action>(null);
  const [retour, setRetour] = useState<Retour>((location.state as { retour?: Retour } | null)?.retour ?? null);
  const [dialogue, setDialogue] = useState<"comparer" | "doublon" | "refuser" | null>(null);
  const [motif, setMotif] = useState("");
  const [fin, setFin] = useState<Fin>(null);
  const boutonPdf = useRef<HTMLButtonElement>(null);
  const entreePdf = useRef<HTMLInputElement>(null);

  const appliquerRevue = useCallback((d: Revue | null) => {
    setRevue(d);
    const v = d
      ? versValeurs({
        theme: d.champs.theme.valeur as string | null, auteurs: d.champs.auteurs.valeur as string[] | null,
        encadrants: d.champs.encadrants.valeur as string[] | null, annee: d.champs.annee.valeur as number | null,
        filiere: d.champs.filiere.valeur as string | null, resume: d.champs.resume.valeur as string | null,
      })
      : FICHE_VIDE;
    const a = d ? { acces: d.acces, embargo_until: d.embargo_until } : ACCES_DEFAUT;
    setInitial(v); setValeurs(v); setAccesInitial(a); setAcces(a); setErreurs({});
  }, []);

  const charger = useCallback(async () => {
    setChargement({ etat: "chargement" });
    try {
      const [refs, d] = await Promise.all([memoiresApi.references(), nouveau ? Promise.resolve(null) : memoiresApi.lireRevue(id)]);
      setFilieres(refs.filieres);
      appliquerRevue(d);
      setChargement({ etat: "pret" });
    } catch (err) {
      if (isNotImplemented(err)) setChargement({ etat: "indisponible", message: messageDe(err, "") });
      else setChargement({ etat: "erreur", erreur: err instanceof ApiError ? err : null, message: messageDe(err, "Impossible de charger la fiche.") });
    }
  }, [id, nouveau, appliquerRevue]);

  useEffect(() => {
    setFin(null);
    setPdf(null);
    setApercu({ url: null, chargement: false });
    void charger();
  }, [charger]);

  const saisieManuelle = nouveau || revue?.traitement === "non_reconnu";
  const dejaTraitee = !!revue && revue.status !== "a_verifier";

  // État de chaque champ : celui de la lecture automatique, ou « Corrigé » dès qu'on le modifie.
  const etats = useMemo<EtatsChamps | undefined>(() => {
    if (!revue || saisieManuelle) return undefined;
    return Object.fromEntries(CHAMPS_FICHE.map((c) => [c, {
      etat: memeValeur(valeurs[c], initial[c]) ? revue.champs[c].etat : "corrige",
      message: revue.champs[c].message,
    }])) as EtatsChamps;
  }, [revue, saisieManuelle, valeurs, initial]);

  const modifie = CHAMPS_FICHE.some((c) => !memeValeur(valeurs[c], initial[c]))
    || acces.acces !== accesInitial.acces || acces.embargo_until !== accesInitial.embargo_until || !!pdf;

  useEffect(() => {
    if (!modifie || fin) return;
    const avertir = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", avertir);
    return () => window.removeEventListener("beforeunload", avertir);
  }, [modifie, fin]);

  function changer<K extends keyof ValeursFiche>(cle: K, valeur: ValeursFiche[K]) {
    setValeurs((v) => ({ ...v, [cle]: valeur }));
    setErreurs((e) => ({ ...e, [cle]: undefined }));
    setRetour(null);
  }

  function changerAcces(a: AccesMemoire) {
    setAcces(a);
    setErreurs((e) => ({ ...e, embargo_until: undefined }));
    setRetour(null);
  }

  async function choisirPdf(fichier: File | undefined) {
    const erreur = controlerPdf(fichier);
    setErreurPdf(erreur);
    if (erreur || !fichier) return;
    setPdf(fichier);
    setApercu({ url: null, chargement: true });
    try {
      setApercu({ url: await premierePageEnImage(fichier), chargement: false });
    } catch {
      setApercu({ url: null, chargement: false });
      setErreurPdf("Le PDF est illisible ou protégé : l'aperçu n'est pas disponible.");
      setPdf(null);
    }
  }

  function fiche(): FicheRevue {
    const corriges = etats ? CHAMPS_FICHE.filter((c) => etats[c].etat === "corrige") : [];
    return { ...versFiche(valeurs), ...acces, corriges };
  }

  function controler(complete: boolean): boolean {
    const f = fiche();
    const e: Erreurs = erreursFiche(f, { complete });
    const embargo = erreurEmbargo(acces.acces, acces.embargo_until);
    if (embargo) e.embargo_until = embargo;
    if (Object.keys(e).length) {
      signalerErreurs(e);
      return false;
    }
    if (nouveau && !pdf) {
      setErreurPdf("Joignez le PDF du mémoire.");
      boutonPdf.current?.focus();
      return false;
    }
    return true;
  }

  function signalerErreurs(e: Erreurs) {
    setErreurs(e);
    const premier = [...CHAMPS_FICHE, "embargo_until" as const].find((c) => e[c]);
    const cible = premier === "embargo_until" ? "revue-acces-date" : `revue-${premier}`;
    requestAnimationFrame(() => document.getElementById(cible)?.focus());
    setRetour({ kind: "error", text: "Certains champs sont à compléter ou à corriger." });
  }

  function traiterErreur(err: unknown, defaut: string) {
    if (err instanceof ApiError && err.code === "doublon_probable") {
      const creee = err.detail.fiche_id;
      if (nouveau && typeof creee === "string") {
        // La fiche a bien été enregistrée : on continue la revue dessus, sans en recréer une à chaque clic.
        navigate(`/revue/${creee}`, { replace: true, state: { retour: { kind: "warn", text: "Fiche enregistrée, mais un mémoire proche existe déjà. Vérifiez-la avant de la publier." } } });
        return;
      }
      setDialogue("doublon");
      return;
    }
    if (err instanceof ApiError && err.detail.fields) { signalerErreurs(err.detail.fields as Erreurs); return; }
    setRetour({ kind: isNotImplemented(err) ? "warn" : "error", text: messageDe(err, defaut) });
  }

  async function enregistrerBrouillon() {
    if (!controler(false)) return;
    setAction("brouillon");
    setRetour(null);
    try {
      if (nouveau && pdf) {
        const cree = await memoiresApi.creerManuellement(fiche(), pdf, false);
        navigate(`/revue/${cree.id}`, { replace: true, state: { retour: { kind: "ok", text: "Brouillon enregistré." } } });
        return;
      }
      appliquerRevue(await memoiresApi.enregistrerBrouillon(id, fiche()));
      setRetour({ kind: "ok", text: "Brouillon enregistré. Vous pouvez reprendre la revue plus tard." });
    } catch (err) {
      traiterErreur(err, "Le brouillon n'a pas pu être enregistré.");
    } finally {
      setAction(null);
    }
  }

  async function publier(confirmerDoublon = false) {
    if (!controler(true)) return;
    if (revue?.doublon && !confirmerDoublon) { setDialogue("doublon"); return; }
    setDialogue(null);
    setAction("publier");
    setRetour(null);
    try {
      const m = nouveau && pdf
        ? await memoiresApi.creerManuellement(fiche(), pdf, true)
        : await memoiresApi.publier(id, fiche(), confirmerDoublon);
      setFin({ type: "publie", id: m.id, theme: m.theme });
    } catch (err) {
      traiterErreur(err, "La fiche n'a pas pu être publiée.");
    } finally {
      setAction(null);
    }
  }

  async function refuser() {
    setAction("refuser");
    try {
      await memoiresApi.refuser(id, motif.trim());
      setDialogue(null);
      setFin({ type: "refuse" });
    } catch (err) {
      setDialogue(null);
      traiterErreur(err, "La fiche n'a pas pu être refusée.");
    } finally {
      setAction(null);
    }
  }

  /* ---------- Rendu ---------- */

  const titre = nouveau ? "Saisir une fiche" : "Vérifier la fiche";
  const entete = (
    <>
      <p className={s.fil}><Link to={LISTE}>Mémoires</Link> / {nouveau ? "Saisie manuelle" : "Revue"}</p>
    </>
  );

  if (fin) {
    return (
      <AppShell title={fin.type === "publie" ? "Fiche publiée" : "Fiche refusée"}>
        <div className={s.page}>
          {entete}
          <h2 className={s.titre}>{fin.type === "publie" ? "Fiche publiée" : "Fiche refusée"}</h2>
          <div className={`${s.carte} ${r.bloc}`}>
            <StatusAlert kind="ok">
              {fin.type === "publie"
                ? `« ${fin.theme} » est maintenant visible dans le catalogue.`
                : "La fiche a quitté la file de revue. Elle n'apparaîtra pas dans le catalogue."}
            </StatusAlert>
            <div className={s.actions}>
              {fin.type === "publie" && (
                <Link to={`/memoires/${fin.id}/modification`} className={`${s.btn} ${s.btnContour}`}>Modifier la fiche</Link>
              )}
              <Link to={`${LISTE}?statut=a_verifier`} className={`${s.btn} ${s.btnPrincipal}`}>Fiche suivante à vérifier</Link>
            </div>
          </div>
        </div>
      </AppShell>
    );
  }

  if (chargement.etat === "indisponible" || chargement.etat === "erreur") {
    const introuvable = chargement.etat === "erreur" && chargement.erreur?.status === 404;
    return (
      <AppShell title={titre}>
        <div className={s.page}>
          {entete}
          <h2 className={s.titre}>{introuvable ? "Fiche introuvable" : titre}</h2>
          <div className={r.bloc}>
            <StatusAlert kind={chargement.etat === "indisponible" ? "warn" : "error"}>{chargement.message}</StatusAlert>
          </div>
          <div className={`${s.actions} ${r.actionsGauche}`}>
            <Link to={LISTE} className={`${s.btn} ${s.btnContour}`}>Retour aux mémoires</Link>
            {chargement.etat === "erreur" && !introuvable && (
              <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => void charger()}>Réessayer</button>
            )}
          </div>
        </div>
      </AppShell>
    );
  }

  const enChargement = chargement.etat === "chargement";
  const occupe = action !== null;
  const bloque = occupe || enChargement || dejaTraitee;
  const zones = etats && revue
    ? (Object.keys(LIBELLES_ZONES) as ChampFiche[]).map((cle) => ({
      cle, libelle: LIBELLES_ZONES[cle] ?? cle, zone: revue.champs[cle].zone, actif: champActif === cle,
    }))
    : [];

  return (
    <AppShell title={titre}>
      <div className={s.page}>
        {entete}
        <div className={s.entete}>
          <div>
            <h2 className={s.titre}>{titre}</h2>
            <p className={s.chapo}>
              {saisieManuelle
                ? "Renseignez la fiche à partir de la page de garde, puis publiez."
                : "Comparez la fiche proposée avec la page de garde, corrigez si besoin, puis publiez."}
            </p>
          </div>
          {revue && (
            <div className={s.pastilles}>
              <PastilleStatut statut={revue.status} />
              <PastilleTraitement traitement={revue.traitement} />
            </div>
          )}
        </div>

        {dejaTraitee && (
          <div className={`${s.alerte} ${s.alerteInfo} ${r.bloc}`} role="status">
            <CircleCheck size={22} aria-hidden />
            <p className={s.alerteTexte}>Cette fiche a déjà été traitée. Ses modifications se font depuis la page du mémoire.</p>
            <Link to={`/memoires/${id}/modification`} className={`${s.btn} ${s.btnContour}`}>Modifier le mémoire</Link>
          </div>
        )}

        {revue?.doublon && !dejaTraitee && (
          <div className={`${s.alerte} ${s.alerteAccent} ${r.bloc}`} role="alert">
            <AlertTriangle size={22} aria-hidden />
            <p className={s.alerteTexte}>
              <strong>Doublon probable.</strong> Un mémoire proche existe déjà : « {revue.doublon.theme} » ({revue.doublon.annee}).
              Vérifiez avant de publier.
            </p>
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDialogue("comparer")}>Comparer</button>
          </div>
        )}

        {revue?.traitement === "non_reconnu" && !dejaTraitee && (
          <div className={r.bloc}>
            <StatusAlert kind="warn">
              La lecture automatique n'a pas abouti. Saisissez la fiche à la main en vous aidant de la page de garde.
            </StatusAlert>
          </div>
        )}

        <div className={r.grille}>
          <div className={r.gauche}>
            {nouveau ? (
              <>
                <PageGarde url={apercu.url} chargement={apercu.chargement} vide="Joignez le PDF pour afficher sa page de garde." />
                <section className={s.carte} aria-labelledby="titre-pdf">
                  <h2 id="titre-pdf" className={s.carteTitre}>Document PDF</h2>
                  {pdf && <p className={r.fichier}><strong>{pdf.name}</strong> · {formaterTaille(pdf.size)}</p>}
                  <input ref={entreePdf} type="file" accept="application/pdf,.pdf" hidden data-testid="revue-pdf"
                    onChange={(e) => { void choisirPdf(e.target.files?.[0]); e.target.value = ""; }} />
                  <button ref={boutonPdf} type="button" className={`${s.btn} ${s.btnContour} ${s.btnLarge}`}
                    onClick={() => entreePdf.current?.click()} disabled={occupe}
                    aria-describedby={erreurPdf ? "revue-pdf-erreur" : "revue-pdf-aide"}>
                    <FileUp size={18} aria-hidden />{pdf ? "Choisir un autre PDF" : "Choisir le PDF"}
                  </button>
                  {erreurPdf
                    ? <p id="revue-pdf-erreur" className={s.erreur} role="alert">{erreurPdf}</p>
                    : <p id="revue-pdf-aide" className={s.note}>PDF uniquement, 50 Mo maximum.</p>}
                </section>
              </>
            ) : (
              <PageGarde url={revue?.page_garde?.url} chargement={enChargement} zones={zones}
                legende={zones.length ? "Les cadres montrent les zones lues automatiquement." : null} />
            )}
          </div>

          <section className={s.carte} aria-labelledby="titre-fiche" aria-busy={enChargement}>
            <div className={`${s.carteTitre} ${r.ficheTitre}`}>
              <h2 id="titre-fiche" className={r.h2}>{saisieManuelle ? "Fiche" : "Fiche proposée"}</h2>
              {etats && <Legende />}
            </div>

            {enChargement ? (
              <div className={`${s.squelette} ${r.squelette}`} aria-hidden />
            ) : (
              <>
                {revue && !saisieManuelle && revue.confiance != null && <Confiance valeur={revue.confiance} />}

                <ChampsFiche prefixe="revue" valeurs={valeurs} onChange={changer} erreurs={erreurs} etats={etats}
                  filieres={filieres} disabled={bloque} onActif={setChampActif} />

                <div className={s.champ}>
                  <div className={s.champLigne}><label className={s.label} htmlFor="revue-acces">Accès</label></div>
                  <select id="revue-acces" className={s.saisie} value={acces.acces} disabled={bloque} aria-describedby="revue-acces-aide"
                    onChange={(e) => {
                      const a = e.target.value as AccesMemoire["acces"];
                      changerAcces({ acces: a, embargo_until: a === "embargo" ? acces.embargo_until : null });
                    }}>
                    {OPTIONS_ACCES.map((o) => <option key={o.valeur} value={o.valeur}>{o.libelle}</option>)}
                  </select>
                  <p id="revue-acces-aide" className={s.aide}>{OPTIONS_ACCES.find((o) => o.valeur === acces.acces)?.aide}</p>
                  {acces.acces === "embargo" && (
                    <DateEmbargo id="revue-acces-date" valeur={acces.embargo_until} erreur={erreurs.embargo_until} disabled={bloque}
                      onChange={(d) => changerAcces({ acces: "embargo", embargo_until: d })} />
                  )}
                </div>

                {retour && <div className={r.retour}><StatusAlert kind={retour.kind}>{retour.text}</StatusAlert></div>}

                {!dejaTraitee && (
                  <div className={`${s.actions} ${r.actions}`}>
                    {!nouveau && (
                      <button type="button" className={`${s.btn} ${s.btnContour}`} disabled={occupe}
                        onClick={() => { setMotif(""); setDialogue("refuser"); }}>
                        <X size={18} aria-hidden /> Refuser
                      </button>
                    )}
                    <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => void enregistrerBrouillon()} disabled={occupe}>
                      {action === "brouillon" && <Loader2 size={18} className={s.tourne} aria-hidden />}
                      Enregistrer le brouillon
                    </button>
                    <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => void publier()} disabled={occupe}>
                      {action === "publier" ? <Loader2 size={18} className={s.tourne} aria-hidden /> : <CircleCheck size={18} aria-hidden />}
                      Publier la fiche
                    </button>
                  </div>
                )}
              </>
            )}
          </section>
        </div>

        <Dialogue ouvert={dialogue === "comparer"} onFermer={() => setDialogue(null)} titre="Comparer avec le mémoire existant" large>
          {revue?.doublon && <Comparaison proposee={valeurs} filieres={filieres} existant={revue.doublon} />}
          <div className={s.actions}>
            <a href={`/memoires/${revue?.doublon?.id}`} target="_blank" rel="noopener" className={`${s.btn} ${s.btnContour}`}>
              Ouvrir le mémoire existant
            </a>
            <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => setDialogue(null)}>Revenir à la revue</button>
          </div>
        </Dialogue>

        <Dialogue ouvert={dialogue === "doublon"} onFermer={() => setDialogue(null)} titre="Publier malgré le doublon probable ?">
          <p className={s.dialogueTexte}>
            {revue?.doublon
              ? <>Un mémoire proche existe déjà : « {revue.doublon.theme} » ({revue.doublon.annee}). </>
              : <>Un mémoire proche existe déjà dans l'archive. </>}
            Publiez seulement s'il s'agit bien d'un travail différent.
          </p>
          <div className={s.actions}>
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDialogue("comparer")}>Comparer</button>
            <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => void publier(true)} disabled={occupe}>
              {action === "publier" && <Loader2 size={18} className={s.tourne} aria-hidden />}
              Publier quand même
            </button>
          </div>
        </Dialogue>

        <Dialogue ouvert={dialogue === "refuser"} onFermer={() => setDialogue(null)} titre="Refuser cette fiche ?">
          <p className={s.dialogueTexte}>La fiche quittera la file de revue et ne sera pas publiée. Le motif est conservé dans l'historique.</p>
          <div className={`${s.champ} ${r.motif}`}>
            <div className={s.champLigne}><label className={s.label} htmlFor="revue-motif">Motif (facultatif)</label></div>
            <textarea id="revue-motif" className={s.saisie} rows={3} maxLength={500} value={motif}
              placeholder="Ex. : document hors périmètre, doublon confirmé…" onChange={(e) => setMotif(e.target.value)} />
          </div>
          <div className={s.actions}>
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDialogue(null)}>Annuler</button>
            <button type="button" className={`${s.btn} ${s.btnDangerPlein}`} onClick={() => void refuser()} disabled={occupe}>
              {action === "refuser" && <Loader2 size={18} className={s.tourne} aria-hidden />}
              Refuser la fiche
            </button>
          </div>
        </Dialogue>
      </div>
    </AppShell>
  );
}

function Legende() {
  return (
    <div className={r.legende}>
      <span className={r.legendeTitre}>Légende :</span>
      {(Object.keys(ETATS) as (keyof typeof ETATS)[]).map((etat) => {
        const { libelle, icone: Icone, classe } = ETATS[etat];
        return <span key={etat} className={`${s.pastille} ${classe}`}><Icone size={14} aria-hidden />{libelle}</span>;
      })}
    </div>
  );
}

function Confiance({ valeur }: { valeur: number }) {
  return (
    <div className={r.confiance}>
      <div className={r.confianceLigne}>
        <span className={s.label}>Indice de confiance</span>
        <div className={r.jauge} aria-hidden><div className={r.jaugeRemplie} style={{ width: `${Math.round(valeur * 100)}%` }} /></div>
        <strong>{valeur.toFixed(2).replace(".", ",")}</strong>
      </div>
      <p className={r.confianceAide}>Aide à la revue, pas une décision : la fiche reste à vérifier.</p>
    </div>
  );
}

function Comparaison({ proposee, filieres, existant }: { proposee: ValeursFiche; filieres: Filiere[]; existant: MemoireProche }) {
  const lignes: [string, string, string][] = [
    ["Thème", proposee.theme, existant.theme],
    ["Auteurs", proposee.auteurs.join(", "), existant.auteurs.join(", ")],
    ["Encadrants", proposee.encadrants.join(", "), existant.encadrants.join(", ")],
    ["Année", proposee.annee, existant.annee == null ? "" : String(existant.annee)],
    ["Filière", filieres.find((f) => f.code === proposee.filiere)?.libelle ?? "", existant.filiere?.libelle ?? ""],
    ["Résumé", proposee.resume, existant.resume],
  ];
  const normaliser = (v: string) => v.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  return (
    <div className={r.tableau}>
      <table>
        <thead>
          <tr><th scope="col"><span className="sr-only">Champ</span></th><th scope="col">Fiche en revue</th><th scope="col">Mémoire existant</th></tr>
        </thead>
        <tbody>
          {lignes.map(([libelle, a, b]) => {
            const identique = a !== "" && normaliser(a) === normaliser(b);
            return (
              <tr key={libelle} className={identique ? r.identique : undefined}>
                <th scope="row">{libelle}</th>
                <td>{a || <span className={r.absent}>Vide</span>}</td>
                <td>{b || <span className={r.absent}>Vide</span>}{identique && <span className="sr-only"> (identique)</span>}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className={s.note}>Les lignes surlignées sont identiques dans les deux fiches.</p>
    </div>
  );
}
