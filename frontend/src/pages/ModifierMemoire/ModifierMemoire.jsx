import { AlertTriangle, Archive, ArchiveRestore, CheckCircle2, Eye, EyeOff, FileText, Loader, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import ChampsFiche from '../../components/Fiche/ChampsFiche.jsx'
import ChoixAcces from '../../components/Fiche/ChoixAcces.jsx'
import Dialogue from '../../components/Fiche/Dialogue.jsx'
import { AccesMemoire, StatutMemoire } from '../../components/Fiche/Pastilles.jsx'
import s from '../../components/Fiche/Fiche.module.css'
import {
  controlerPdf,
  erreursFiche,
  formaterDate,
  formaterTaille,
  memeValeur,
  versApi,
  versFormulaire,
} from '../../components/Fiche/regles.js'
import { SIMULATION, fichesApi } from '../../services/fiches.js'
import m from './ModifierMemoire.module.css'

const CHAMPS = ['theme', 'auteurs', 'encadrants', 'annee', 'filiere', 'resume']
const LISTE = '/gestion-memoires'

const ACTIONS_STATUT = {
  depublier: {
    titre: 'Dépublier ce mémoire ?',
    texte: "Il disparaîtra du catalogue des étudiants et des enseignants. Vous pourrez le republier à tout moment.",
    bouton: 'Dépublier',
    succes: 'Mémoire dépublié : il n’apparaît plus dans le catalogue.',
  },
  republier: {
    titre: 'Republier ce mémoire ?',
    texte: 'Il sera de nouveau visible dans le catalogue, selon son niveau d’accès.',
    bouton: 'Republier',
    succes: 'Mémoire republié.',
  },
  archiver: {
    titre: 'Archiver ce mémoire ?',
    texte: "Il sera retiré du catalogue et ne pourra plus être modifié. Seul l'administrateur peut le restaurer.",
    bouton: 'Archiver',
    danger: true,
    succes: 'Mémoire archivé.',
  },
  restaurer: {
    titre: 'Restaurer ce mémoire ?',
    texte: 'Il redeviendra modifiable, à l’état dépublié. Republiez-le pour le rendre visible dans le catalogue.',
    bouton: 'Restaurer',
    succes: 'Mémoire restauré, à l’état dépublié.',
  },
}

export default function ModifierMemoire() {
  const { id } = useParams()

  const [memoire, setMemoire] = useState(null)
  const [filieres, setFilieres] = useState([])
  const [chargement, setChargement] = useState(true)
  const [erreurChargement, setErreurChargement] = useState(null)

  // Fiche
  const [initial, setInitial] = useState(null)
  const [valeurs, setValeurs] = useState(null)
  const [erreurs, setErreurs] = useState({})
  const [retourFiche, setRetourFiche] = useState(null)

  // PDF
  const [nouveauPdf, setNouveauPdf] = useState(null)
  const [retourPdf, setRetourPdf] = useState(null)
  const entreePdf = useRef(null)

  // Accès
  const [acces, setAcces] = useState({ acces: 'normal', embargo_until: null })
  const [erreurAcces, setErreurAcces] = useState(null)
  const [retourAcces, setRetourAcces] = useState(null)

  // Publication
  const [actionStatut, setActionStatut] = useState(null)
  const [retourStatut, setRetourStatut] = useState(null)

  const [enCours, setEnCours] = useState(null)

  const appliquer = useCallback((d) => {
    setMemoire(d)
    const v = versFormulaire(d)
    setInitial(v)
    setValeurs(v)
    setAcces({ acces: d.acces, embargo_until: d.embargo_until })
    setErreurs({})
    setErreurAcces(null)
  }, [])

  const charger = useCallback(async () => {
    setChargement(true)
    setErreurChargement(null)
    try {
      const [refs, d] = await Promise.all([fichesApi.references(), fichesApi.lireMemoire(id)])
      setFilieres(refs.filieres)
      appliquer(d)
    } catch (e) {
      setErreurChargement(e)
    } finally {
      setChargement(false)
    }
  }, [id, appliquer])

  useEffect(() => {
    charger()
  }, [charger])

  const ficheModifiee = !!valeurs && CHAMPS.some((c) => !memeValeur(valeurs[c], initial[c]))
  const accesModifie =
    !!memoire && (acces.acces !== memoire.acces || (acces.acces === 'embargo' && acces.embargo_until !== memoire.embargo_until))

  useEffect(() => {
    if (!ficheModifiee && !accesModifie) return undefined
    const avertir = (e) => e.preventDefault()
    window.addEventListener('beforeunload', avertir)
    return () => window.removeEventListener('beforeunload', avertir)
  }, [ficheModifiee, accesModifie])

  /* ---------- Actions ---------- */

  async function enregistrerFiche(e) {
    e.preventDefault()
    const f = versApi(valeurs)
    const err = erreursFiche(f, { publication: true })
    if (Object.keys(err).length) {
      setErreurs(err)
      const premier = CHAMPS.find((c) => err[c])
      requestAnimationFrame(() => document.getElementById(`modif-${premier}`)?.focus())
      setRetourFiche({ type: 'erreur', texte: 'Certains champs sont à compléter ou à corriger.' })
      return
    }
    setEnCours('fiche')
    setRetourFiche(null)
    try {
      const d = await fichesApi.modifierFiche(id, f)
      setMemoire(d)
      const v = versFormulaire(d)
      setInitial(v)
      setValeurs(v)
      setRetourFiche({ type: 'succes', texte: 'Modifications enregistrées.' })
    } catch (er) {
      if (er.champs) setErreurs(er.champs)
      setRetourFiche({ type: 'erreur', texte: er.message })
    } finally {
      setEnCours(null)
    }
  }

  function annulerFiche() {
    setValeurs(initial)
    setErreurs({})
    setRetourFiche(null)
  }

  function choisirPdf(fichier) {
    const erreur = controlerPdf(fichier)
    if (erreur) {
      setRetourPdf({ type: 'erreur', texte: erreur })
      return
    }
    setRetourPdf(null)
    setNouveauPdf(fichier)
  }

  async function remplacerPdf() {
    setEnCours('pdf')
    try {
      const d = await fichesApi.remplacerPdf(id, nouveauPdf)
      setMemoire((ancien) => ({ ...ancien, pdf: d.pdf }))
      setRetourPdf({ type: 'succes', texte: 'PDF remplacé. L’ancienne version reste tracée.' })
    } catch (er) {
      setRetourPdf({ type: 'erreur', texte: er.message })
    } finally {
      setNouveauPdf(null)
      setEnCours(null)
    }
  }

  async function enregistrerAcces() {
    const err = erreursFiche(acces, { seulementAcces: true })
    if (err.embargo_until) {
      setErreurAcces(err.embargo_until)
      requestAnimationFrame(() => document.getElementById('acces-date')?.focus())
      return
    }
    setEnCours('acces')
    setRetourAcces(null)
    try {
      const d = await fichesApi.modifierAcces(id, acces.acces, acces.embargo_until)
      setMemoire((ancien) => ({ ...ancien, acces: d.acces, embargo_until: d.embargo_until }))
      setAcces({ acces: d.acces, embargo_until: d.embargo_until })
      setRetourAcces({ type: 'succes', texte: 'Accès mis à jour.' })
    } catch (er) {
      if (er.champs?.embargo_until) setErreurAcces(er.champs.embargo_until)
      else setRetourAcces({ type: 'erreur', texte: er.message })
    } finally {
      setEnCours(null)
    }
  }

  async function changerStatut() {
    const action = actionStatut
    setEnCours('statut')
    setRetourStatut(null)
    try {
      const d = await fichesApi.changerStatut(id, action)
      setMemoire((ancien) => ({ ...ancien, status: d.status }))
      setRetourStatut({ type: 'succes', texte: ACTIONS_STATUT[action].succes })
    } catch (er) {
      setRetourStatut({ type: 'erreur', texte: er.message })
    } finally {
      setActionStatut(null)
      setEnCours(null)
    }
  }

  /* ---------- Rendu ---------- */

  const entete = (
    <>
      {SIMULATION && <p className={s.bandeauSimulation}>Données simulées : le backend n'est pas encore branché.</p>}
      <p className={s.fil}>
        <Link to={LISTE}>Mémoires</Link> / Modifier
      </p>
    </>
  )

  if (erreurChargement) {
    const introuvable = erreurChargement.statut === 404
    return (
      <div className={s.page}>
        {entete}
        <h1 className={s.titre}>{introuvable ? 'Mémoire introuvable' : 'Modifier un mémoire'}</h1>
        <div className={`${s.alerte} ${s.alerteErreur} ${m.bloc}`} role="alert">
          <AlertTriangle size={22} aria-hidden />
          <p className={s.alerteTexte}>{erreurChargement.message}</p>
          {introuvable ? (
            <Link to={LISTE} className={`${s.btn} ${s.btnContour}`}>
              Retour aux mémoires
            </Link>
          ) : (
            <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={charger}>
              Réessayer
            </button>
          )}
        </div>
      </div>
    )
  }

  if (chargement || !memoire) {
    return (
      <div className={s.page} aria-busy>
        {entete}
        <h1 className={s.titre}>Modifier un mémoire</h1>
        <div className={m.grille}>
          <div className={`${s.squelette} ${m.squeletteFiche}`} />
          <div className={m.cote}>
            <div className={`${s.squelette} ${m.squeletteCarte}`} />
            <div className={`${s.squelette} ${m.squeletteCarte}`} />
          </div>
        </div>
      </div>
    )
  }

  const archive = memoire.status === 'archive'
  const occupe = enCours !== null
  const action = actionStatut && ACTIONS_STATUT[actionStatut]

  return (
    <div className={s.page}>
      {entete}
      <div className={s.entete}>
        <h1 className={s.titre}>Modifier un mémoire</h1>
        <div className={s.pastilles}>
          <StatutMemoire statut={memoire.status} />
          <AccesMemoire acces={memoire.acces} jusquau={memoire.embargo_until} />
        </div>
      </div>

      {archive && (
        <div className={`${s.alerte} ${s.alerteInfo} ${m.bloc}`} role="status">
          <Archive size={22} aria-hidden />
          <p className={s.alerteTexte}>
            Ce mémoire est archivé : il est retiré du catalogue et ne peut pas être modifié.
            {memoire.permissions.peut_restaurer
              ? ' Restaurez-le pour le modifier.'
              : " Seul l'administrateur peut le restaurer."}
          </p>
        </div>
      )}

      <div className={m.grille}>
        <form className={s.carte} onSubmit={enregistrerFiche} aria-labelledby="titre-fiche" noValidate>
          <h2 id="titre-fiche" className={s.carteTitre}>
            Fiche
          </h2>
          <ChampsFiche
            prefixe="modif"
            valeurs={valeurs}
            onChange={(cle, v) => {
              setValeurs((old) => ({ ...old, [cle]: v }))
              setErreurs((e) => ({ ...e, [cle]: undefined }))
              setRetourFiche(null)
            }}
            erreurs={erreurs}
            filieres={filieres}
            disabled={archive || enCours === 'fiche'}
          />
          <Retour retour={retourFiche} />
          {!archive && (
            <div className={s.actions}>
              <button
                type="button"
                className={`${s.btn} ${s.btnContour}`}
                onClick={annulerFiche}
                disabled={!ficheModifiee || occupe}
              >
                Annuler
              </button>
              <button type="submit" className={`${s.btn} ${s.btnPrincipal}`} disabled={!ficheModifiee || occupe}>
                {enCours === 'fiche' && <Loader size={18} className={s.tourne} aria-hidden />}
                Enregistrer les modifications
              </button>
            </div>
          )}
        </form>

        <div className={m.cote}>
          <section className={s.carte} aria-labelledby="titre-pdf">
            <h2 id="titre-pdf" className={s.carteTitre}>
              Document PDF
            </h2>
            <div className={m.fichier}>
              <FileText size={22} aria-hidden className={m.fichierIcone} />
              <div className={m.fichierTexte}>
                <span className={m.fichierNom}>{memoire.pdf.nom}</span>
                <span className={m.fichierMeta}>
                  {memoire.pdf.pages} pages · {formaterTaille(memoire.pdf.taille_octets)}
                </span>
              </div>
            </div>
            <input
              ref={entreePdf}
              type="file"
              accept="application/pdf,.pdf"
              hidden
              onChange={(e) => {
                choisirPdf(e.target.files?.[0])
                e.target.value = ''
              }}
            />
            <button
              type="button"
              className={`${s.btn} ${s.btnContour} ${s.btnLarge} ${m.espace}`}
              onClick={() => entreePdf.current?.click()}
              disabled={archive || occupe}
            >
              {enCours === 'pdf' ? <Loader size={18} className={s.tourne} aria-hidden /> : <RefreshCw size={18} aria-hidden />}
              Remplacer le PDF
            </button>
            <Retour retour={retourPdf} />
            <p className={s.note}>L’ancienne version reste tracée. PDF uniquement, 50 Mo maximum.</p>
          </section>

          <section className={s.carte} aria-labelledby="titre-acces">
            <h2 id="titre-acces" className={s.carteTitre}>
              Accès
            </h2>
            <ChoixAcces
              nom="acces"
              acces={acces.acces}
              jusquau={acces.embargo_until}
              onChange={(a) => {
                setAcces(a)
                setErreurAcces(null)
                setRetourAcces(null)
              }}
              erreurDate={erreurAcces}
              disabled={archive || enCours === 'acces'}
            />
            <Retour retour={retourAcces} />
            {accesModifie && (
              <div className={s.actions}>
                <button
                  type="button"
                  className={`${s.btn} ${s.btnContour}`}
                  onClick={() => {
                    setAcces({ acces: memoire.acces, embargo_until: memoire.embargo_until })
                    setErreurAcces(null)
                  }}
                  disabled={occupe}
                >
                  Annuler
                </button>
                <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={enregistrerAcces} disabled={occupe}>
                  {enCours === 'acces' && <Loader size={18} className={s.tourne} aria-hidden />}
                  Appliquer
                </button>
              </div>
            )}
          </section>

          <section className={s.carte} aria-labelledby="titre-publication">
            <div className={s.carteTitre}>
              <h2 id="titre-publication" className={m.h2}>
                Publication
              </h2>
              <StatutMemoire statut={memoire.status} />
            </div>
            <div className={m.boutons}>
              {memoire.status === 'publie' && (
                <button
                  type="button"
                  className={`${s.btn} ${s.btnContour}`}
                  onClick={() => setActionStatut('depublier')}
                  disabled={occupe}
                >
                  <EyeOff size={18} aria-hidden /> Dépublier
                </button>
              )}
              {memoire.status === 'depublie' && (
                <button
                  type="button"
                  className={`${s.btn} ${s.btnContour}`}
                  onClick={() => setActionStatut('republier')}
                  disabled={occupe}
                >
                  <Eye size={18} aria-hidden /> Republier
                </button>
              )}
              {!archive && (
                <button
                  type="button"
                  className={`${s.btn} ${s.btnDanger}`}
                  onClick={() => setActionStatut('archiver')}
                  disabled={occupe}
                >
                  <Archive size={18} aria-hidden /> Archiver
                </button>
              )}
              {archive && memoire.permissions.peut_restaurer && (
                <button
                  type="button"
                  className={`${s.btn} ${s.btnPrincipal}`}
                  onClick={() => setActionStatut('restaurer')}
                  disabled={occupe}
                >
                  <ArchiveRestore size={18} aria-hidden /> Restaurer
                </button>
              )}
            </div>
            <Retour retour={retourStatut} />
            <p className={s.note}>
              {archive
                ? memoire.permissions.peut_restaurer
                  ? 'La restauration remet le mémoire à l’état dépublié.'
                  : "Seul l'administrateur peut restaurer un mémoire archivé."
                : "L'archivage retire le mémoire du catalogue. L'administrateur peut le restaurer."}
            </p>
            {memoire.acces === 'embargo' && memoire.status === 'publie' && (
              <p className={s.note}>
                Publié, mais ni lisible ni interrogeable avant le {formaterDate(memoire.embargo_until)}.
              </p>
            )}
          </section>
        </div>
      </div>

      <Dialogue ouvert={!!nouveauPdf} onFermer={() => setNouveauPdf(null)} titre="Remplacer le PDF ?">
        <p className={s.dialogueTexte}>
          <strong>{memoire.pdf.nom}</strong> sera remplacé par <strong>{nouveauPdf?.name}</strong> (
          {nouveauPdf && formaterTaille(nouveauPdf.size)}). L’ancienne version reste tracée.
        </p>
        <div className={s.actions}>
          <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setNouveauPdf(null)} disabled={occupe}>
            Annuler
          </button>
          <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={remplacerPdf} disabled={occupe}>
            {enCours === 'pdf' && <Loader size={18} className={s.tourne} aria-hidden />}
            Remplacer
          </button>
        </div>
      </Dialogue>

      <Dialogue ouvert={!!action} onFermer={() => setActionStatut(null)} titre={action?.titre}>
        <p className={s.dialogueTexte}>{action?.texte}</p>
        <div className={s.actions}>
          <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setActionStatut(null)} disabled={occupe}>
            Annuler
          </button>
          <button
            type="button"
            className={`${s.btn} ${action?.danger ? s.btnDangerPlein : s.btnPrincipal}`}
            onClick={changerStatut}
            disabled={occupe}
          >
            {enCours === 'statut' && <Loader size={18} className={s.tourne} aria-hidden />}
            {action?.bouton}
          </button>
        </div>
      </Dialogue>
    </div>
  )
}

function Retour({ retour }) {
  if (!retour) return null
  const succes = retour.type === 'succes'
  return (
    <div className={`${s.alerte} ${succes ? s.alerteSucces : s.alerteErreur} ${m.retour}`} role={succes ? 'status' : 'alert'}>
      {succes ? <CheckCircle2 size={20} aria-hidden /> : <AlertTriangle size={20} aria-hidden />}
      <p className={s.alerteTexte}>{retour.texte}</p>
    </div>
  )
}
