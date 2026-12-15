import { AlertTriangle, CheckCircle2, CircleCheck, FileUp, Loader, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import ChampsFiche from '../../components/Fiche/ChampsFiche.jsx'
import Dialogue from '../../components/Fiche/Dialogue.jsx'
import PageGarde from '../../components/Fiche/PageGarde.jsx'
import { ETATS, StatutMemoire, Traitement } from '../../components/Fiche/Pastilles.jsx'
import { premierePageEnImage } from '../../components/Fiche/apercuPdf.js'
import s from '../../components/Fiche/Fiche.module.css'
import {
  OPTIONS_ACCES,
  aujourdhui,
  controlerPdf,
  erreursFiche,
  formaterTaille,
  memeValeur,
  versApi,
  versFormulaire,
} from '../../components/Fiche/regles.js'
import { SIMULATION, fichesApi } from '../../services/fiches.js'
import r from './RevueFiche.module.css'

const CHAMPS = ['theme', 'auteurs', 'encadrants', 'annee', 'filiere', 'resume']
const LIBELLES_ZONES = { theme: 'Thème', auteurs: 'Auteurs', encadrants: 'Encadrants', annee: 'Année' }
const VIDE = { theme: '', auteurs: [], encadrants: [], annee: '', filiere: '', resume: '' }
const LISTE = '/gestion-memoires'

export default function RevueFiche() {
  const { id } = useParams()
  const nouveau = id === 'nouveau'
  const navigate = useNavigate()
  const location = useLocation()

  const [revue, setRevue] = useState(null)
  const [filieres, setFilieres] = useState([])
  const [chargement, setChargement] = useState(true)
  const [erreurChargement, setErreurChargement] = useState(null)

  const [initial, setInitial] = useState(VIDE)
  const [valeurs, setValeurs] = useState(VIDE)
  const [accesInitial, setAccesInitial] = useState({ acces: 'normal', embargo_until: null })
  const [acces, setAcces] = useState(accesInitial)
  const [erreurs, setErreurs] = useState({})
  const [champActif, setChampActif] = useState(null)

  const [pdf, setPdf] = useState(null)
  const [apercu, setApercu] = useState({ url: null, chargement: false })
  const [erreurPdf, setErreurPdf] = useState(null)

  const [action, setAction] = useState(null)
  const [message, setMessage] = useState(location.state?.message ?? null)
  const [dialogue, setDialogue] = useState(null)
  const [motif, setMotif] = useState('')
  const [termine, setTermine] = useState(null)
  const choixPdf = useRef(null)
  const entreePdf = useRef(null)

  const charger = useCallback(async () => {
    setChargement(true)
    setErreurChargement(null)
    try {
      const [refs, donnees] = await Promise.all([fichesApi.references(), nouveau ? null : fichesApi.lireRevue(id)])
      setFilieres(refs.filieres)
      appliquerRevue(donnees)
    } catch (e) {
      setErreurChargement(e)
    } finally {
      setChargement(false)
    }
  }, [id, nouveau])

  function appliquerRevue(donnees) {
    setRevue(donnees)
    const v = donnees
      ? versFormulaire(Object.fromEntries(CHAMPS.map((c) => [c, donnees.champs[c].valeur])))
      : VIDE
    const a = donnees ? { acces: donnees.acces, embargo_until: donnees.embargo_until } : { acces: 'normal', embargo_until: null }
    setInitial(v)
    setValeurs(v)
    setAccesInitial(a)
    setAcces(a)
    setErreurs({})
  }

  useEffect(() => {
    setTermine(null)
    setPdf(null)
    setApercu({ url: null, chargement: false })
    charger()
  }, [charger])

  const saisieManuelle = nouveau || revue?.traitement === 'non_reconnu'
  const dejaTraitee = revue && revue.status !== 'a_verifier'

  // État de chaque champ : celui de la lecture automatique, ou « Corrigé » dès qu'on le modifie.
  const etats = useMemo(() => {
    if (!revue || saisieManuelle) return undefined
    return Object.fromEntries(
      CHAMPS.map((c) => {
        const change = !memeValeur(valeurs[c], initial[c])
        return [c, { etat: change ? 'corrige' : revue.champs[c].etat, message: revue.champs[c].message }]
      }),
    )
  }, [revue, saisieManuelle, valeurs, initial])

  const modifie =
    CHAMPS.some((c) => !memeValeur(valeurs[c], initial[c])) ||
    acces.acces !== accesInitial.acces ||
    acces.embargo_until !== accesInitial.embargo_until ||
    !!pdf

  useEffect(() => {
    if (!modifie || termine) return undefined
    const avertir = (e) => e.preventDefault()
    window.addEventListener('beforeunload', avertir)
    return () => window.removeEventListener('beforeunload', avertir)
  }, [modifie, termine])

  function changer(cle, valeur) {
    setValeurs((v) => ({ ...v, [cle]: valeur }))
    setErreurs((e) => ({ ...e, [cle]: undefined }))
    setMessage(null)
  }

  function changerAcces(a) {
    setAcces(a)
    setErreurs((e) => ({ ...e, embargo_until: undefined }))
    setMessage(null)
  }

  async function choisirPdf(fichier) {
    const erreur = controlerPdf(fichier)
    setErreurPdf(erreur)
    if (erreur) return
    setPdf(fichier)
    setApercu({ url: null, chargement: true })
    try {
      setApercu({ url: await premierePageEnImage(fichier), chargement: false })
    } catch {
      setApercu({ url: null, chargement: false })
      setErreurPdf("Le PDF est illisible ou protégé : l'aperçu n'est pas disponible.")
      setPdf(null)
    }
  }

  function fiche() {
    const corriges = etats ? CHAMPS.filter((c) => etats[c].etat === 'corrige') : []
    return { ...versApi(valeurs), ...acces, corriges }
  }

  function signalerErreurs(e) {
    setErreurs(e)
    const premier = [...CHAMPS, 'embargo_until'].find((c) => e[c])
    const cible = premier === 'embargo_until' ? 'revue-acces-date' : `revue-${premier}`
    requestAnimationFrame(() => document.getElementById(cible)?.focus())
    setMessage({ type: 'erreur', texte: 'Certains champs sont à compléter ou à corriger.' })
  }

  function traiterErreur(e) {
    if (e.code === 'doublon_probable') {
      setDialogue('doublon')
      return
    }
    if (e.champs) signalerErreurs(e.champs)
    else setMessage({ type: 'erreur', texte: e.message })
  }

  async function enregistrerBrouillon() {
    const f = fiche()
    const e = erreursFiche(f)
    if (Object.keys(e).length) return signalerErreurs(e)
    if (nouveau && !pdf) {
      setErreurPdf('Joignez le PDF du mémoire.')
      choixPdf.current?.focus()
      return
    }
    setAction('brouillon')
    setMessage(null)
    try {
      if (nouveau) {
        const cree = await fichesApi.creerManuellement(f, pdf, { publier: false })
        navigate(`/revue/${cree.id}`, {
          replace: true,
          state: { message: { type: 'succes', texte: 'Brouillon enregistré.' } },
        })
        return
      }
      appliquerRevue(await fichesApi.enregistrerBrouillon(id, f))
      setMessage({ type: 'succes', texte: 'Brouillon enregistré. Vous pouvez reprendre la revue plus tard.' })
    } catch (err) {
      traiterErreur(err)
    } finally {
      setAction(null)
    }
  }

  async function publier(confirmerDoublon = false) {
    const f = fiche()
    const e = erreursFiche(f, { publication: true })
    if (Object.keys(e).length) return signalerErreurs(e)
    if (nouveau && !pdf) {
      setErreurPdf('Joignez le PDF du mémoire.')
      choixPdf.current?.focus()
      return
    }
    if (revue?.doublon && !confirmerDoublon) {
      setDialogue('doublon')
      return
    }
    setDialogue(null)
    setAction('publier')
    setMessage(null)
    try {
      const publie = nouveau
        ? await fichesApi.creerManuellement(f, pdf, { publier: true })
        : await fichesApi.publier(id, f, { confirmerDoublon })
      setTermine({ type: 'publie', id: publie.id, theme: publie.theme })
    } catch (err) {
      traiterErreur(err)
    } finally {
      setAction(null)
    }
  }

  async function refuser() {
    setAction('refuser')
    try {
      await fichesApi.refuser(id, motif.trim())
      setDialogue(null)
      setTermine({ type: 'refuse' })
    } catch (err) {
      setDialogue(null)
      traiterErreur(err)
    } finally {
      setAction(null)
    }
  }

  /* ---------- Rendu ---------- */

  const entete = (
    <>
      {SIMULATION && <p className={s.bandeauSimulation}>Données simulées : le backend n'est pas encore branché.</p>}
      <p className={s.fil}>
        <Link to={LISTE}>Mémoires</Link> / {nouveau ? 'Saisie manuelle' : 'Revue'}
      </p>
    </>
  )

  if (termine) {
    return (
      <div className={s.page}>
        {entete}
        <h1 className={s.titre}>{termine.type === 'publie' ? 'Fiche publiée' : 'Fiche refusée'}</h1>
        <div className={`${s.carte} ${r.fin}`}>
          <div className={`${s.alerte} ${termine.type === 'publie' ? s.alerteSucces : s.alerteInfo}`} role="status">
            {termine.type === 'publie' ? <CheckCircle2 size={22} aria-hidden /> : <X size={22} aria-hidden />}
            <p className={s.alerteTexte}>
              {termine.type === 'publie'
                ? `« ${termine.theme} » est maintenant visible dans le catalogue.`
                : "La fiche a quitté la file de revue. Elle n'apparaîtra pas dans le catalogue."}
            </p>
          </div>
          <div className={s.actions}>
            {termine.type === 'publie' && (
              <Link to={`/memoires/${termine.id}/modifier`} className={`${s.btn} ${s.btnContour}`}>
                Modifier la fiche
              </Link>
            )}
            <Link to={`${LISTE}?statut=a_verifier`} className={`${s.btn} ${s.btnPrincipal}`}>
              Fiche suivante à vérifier
            </Link>
          </div>
        </div>
      </div>
    )
  }

  if (erreurChargement) {
    const introuvable = erreurChargement.statut === 404
    return (
      <div className={s.page}>
        {entete}
        <h1 className={s.titre}>{introuvable ? 'Fiche introuvable' : 'Vérifier la fiche'}</h1>
        <div className={`${s.alerte} ${s.alerteErreur} ${r.bloc}`} role="alert">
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

  const occupe = action !== null
  const bloque = occupe || chargement || dejaTraitee
  const zones = etats
    ? Object.entries(LIBELLES_ZONES).map(([cle, libelle]) => ({
        cle,
        libelle,
        zone: revue.champs[cle].zone,
        actif: champActif === cle,
      }))
    : []

  return (
    <div className={s.page}>
      {entete}
      <div className={s.entete}>
        <div>
          <h1 className={s.titre}>{nouveau ? 'Saisir une fiche' : 'Vérifier la fiche'}</h1>
          <p className={s.chapo}>
            {saisieManuelle
              ? 'Renseignez la fiche à partir de la page de garde, puis publiez.'
              : 'Comparez la fiche proposée avec la page de garde, corrigez si besoin, puis publiez.'}
          </p>
        </div>
        {revue && (
          <div className={s.pastilles}>
            <StatutMemoire statut={revue.status} />
            <Traitement traitement={revue.traitement} />
          </div>
        )}
      </div>

      {dejaTraitee && (
        <div className={`${s.alerte} ${s.alerteInfo} ${r.bloc}`} role="status">
          <CircleCheck size={22} aria-hidden />
          <p className={s.alerteTexte}>Cette fiche a déjà été traitée. Ses modifications se font depuis la page du mémoire.</p>
          <Link to={`/memoires/${id}/modifier`} className={`${s.btn} ${s.btnContour}`}>
            Modifier le mémoire
          </Link>
        </div>
      )}

      {revue?.doublon && !dejaTraitee && (
        <div className={`${s.alerte} ${s.alerteAccent} ${r.bloc}`} role="alert">
          <AlertTriangle size={22} aria-hidden />
          <p className={s.alerteTexte}>
            <strong>Doublon probable.</strong> Un mémoire proche existe déjà : « {revue.doublon.theme} » (
            {revue.doublon.annee}). Vérifiez avant de publier.
          </p>
          <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDialogue('comparer')}>
            Comparer
          </button>
        </div>
      )}

      {revue?.traitement === 'non_reconnu' && !dejaTraitee && (
        <div className={`${s.alerte} ${s.alerteInfo} ${r.bloc}`} role="status">
          <AlertTriangle size={22} aria-hidden />
          <p className={s.alerteTexte}>
            La lecture automatique n'a pas abouti. Saisissez la fiche à la main en vous aidant de la page de garde.
          </p>
        </div>
      )}

      <div className={r.grille}>
        <div className={r.gauche}>
          {nouveau ? (
            <>
              <PageGarde
                url={apercu.url}
                chargement={apercu.chargement}
                vide="Joignez le PDF pour afficher sa page de garde."
              />
              <section className={`${s.carte} ${r.depot}`} aria-labelledby="titre-pdf">
                <h2 id="titre-pdf" className={s.carteTitre}>
                  Document PDF
                </h2>
                {pdf && (
                  <p className={r.fichier}>
                    <strong>{pdf.name}</strong> · {formaterTaille(pdf.size)}
                  </p>
                )}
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
                  ref={choixPdf}
                  type="button"
                  className={`${s.btn} ${s.btnContour} ${s.btnLarge}`}
                  onClick={() => entreePdf.current?.click()}
                  disabled={occupe}
                  aria-describedby={erreurPdf ? 'revue-pdf-erreur' : 'revue-pdf-aide'}
                >
                  <FileUp size={18} aria-hidden />
                  {pdf ? 'Choisir un autre PDF' : 'Choisir le PDF'}
                </button>
                {erreurPdf ? (
                  <p id="revue-pdf-erreur" className={s.erreur} role="alert">
                    {erreurPdf}
                  </p>
                ) : (
                  <p id="revue-pdf-aide" className={s.note}>
                    PDF uniquement, 50 Mo maximum.
                  </p>
                )}
              </section>
            </>
          ) : (
            <PageGarde
              url={revue?.page_garde?.url}
              chargement={chargement}
              zones={zones}
              legende={zones.length ? 'Les cadres montrent les zones lues automatiquement.' : null}
            />
          )}
        </div>

        <section className={`${s.carte} ${r.fiche}`} aria-labelledby="titre-fiche" aria-busy={chargement}>
          <div className={`${s.carteTitre} ${r.ficheTitre}`}>
            <h2 id="titre-fiche" className={r.h2}>
              {saisieManuelle ? 'Fiche' : 'Fiche proposée'}
            </h2>
            {etats && <Legende />}
          </div>

          {chargement ? (
            <div className={`${s.squelette} ${r.squelette}`} aria-hidden />
          ) : (
            <>
              {revue && !saisieManuelle && revue.confiance != null && <Confiance valeur={revue.confiance} />}

              <ChampsFiche
                prefixe="revue"
                valeurs={valeurs}
                onChange={changer}
                erreurs={erreurs}
                etats={etats}
                filieres={filieres}
                disabled={bloque}
                onActif={setChampActif}
              />

              <div className={s.champ}>
                <div className={s.champLigne}>
                  <label className={s.label} htmlFor="revue-acces">
                    Accès
                  </label>
                </div>
                <select
                  id="revue-acces"
                  className={s.saisie}
                  value={acces.acces}
                  onChange={(e) =>
                    changerAcces({ acces: e.target.value, embargo_until: e.target.value === 'embargo' ? acces.embargo_until : null })
                  }
                  disabled={bloque}
                  aria-describedby="revue-acces-aide"
                >
                  {OPTIONS_ACCES.map((o) => (
                    <option key={o.valeur} value={o.valeur}>
                      {o.libelle}
                    </option>
                  ))}
                </select>
                <p id="revue-acces-aide" className={s.aide}>
                  {OPTIONS_ACCES.find((o) => o.valeur === acces.acces)?.aide}
                </p>
                {acces.acces === 'embargo' && (
                  <div className={s.optionDate}>
                    <label htmlFor="revue-acces-date">Jusqu'au</label>
                    <input
                      id="revue-acces-date"
                      type="date"
                      className={`${s.saisie} ${erreurs.embargo_until ? s.saisieErreur : ''}`}
                      min={aujourdhui()}
                      value={acces.embargo_until ?? ''}
                      onChange={(e) => changerAcces({ acces: 'embargo', embargo_until: e.target.value || null })}
                      disabled={bloque}
                      aria-invalid={!!erreurs.embargo_until || undefined}
                      aria-describedby={erreurs.embargo_until ? 'revue-acces-date-erreur' : undefined}
                    />
                    {erreurs.embargo_until && (
                      <p id="revue-acces-date-erreur" className={s.erreur} role="alert">
                        {erreurs.embargo_until}
                      </p>
                    )}
                  </div>
                )}
              </div>

              {message && (
                <div
                  className={`${s.alerte} ${message.type === 'succes' ? s.alerteSucces : s.alerteErreur} ${r.message}`}
                  role={message.type === 'succes' ? 'status' : 'alert'}
                >
                  {message.type === 'succes' ? <CheckCircle2 size={20} aria-hidden /> : <AlertTriangle size={20} aria-hidden />}
                  <p className={s.alerteTexte}>{message.texte}</p>
                </div>
              )}

              {!dejaTraitee && (
                <div className={`${s.actions} ${r.actions}`}>
                  {!nouveau && (
                    <button
                      type="button"
                      className={`${s.btn} ${s.btnContour}`}
                      onClick={() => {
                        setMotif('')
                        setDialogue('refuser')
                      }}
                      disabled={occupe}
                    >
                      <X size={18} aria-hidden /> Refuser
                    </button>
                  )}
                  <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={enregistrerBrouillon} disabled={occupe}>
                    {action === 'brouillon' && <Loader size={18} className={s.tourne} aria-hidden />}
                    Enregistrer le brouillon
                  </button>
                  <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => publier()} disabled={occupe}>
                    {action === 'publier' ? (
                      <Loader size={18} className={s.tourne} aria-hidden />
                    ) : (
                      <CircleCheck size={18} aria-hidden />
                    )}
                    Publier la fiche
                  </button>
                </div>
              )}
            </>
          )}
        </section>
      </div>

      <Dialogue ouvert={dialogue === 'comparer'} onFermer={() => setDialogue(null)} titre="Comparer avec le mémoire existant" large>
        {revue?.doublon && <Comparaison proposee={{ ...versApi(valeurs), filieres }} existant={revue.doublon} />}
        <div className={s.actions}>
          <a href={`/memoires/${revue?.doublon?.id}`} target="_blank" rel="noopener" className={`${s.btn} ${s.btnContour}`}>
            Ouvrir le mémoire existant
          </a>
          <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => setDialogue(null)}>
            Revenir à la revue
          </button>
        </div>
      </Dialogue>

      <Dialogue ouvert={dialogue === 'doublon'} onFermer={() => setDialogue(null)} titre="Publier malgré le doublon probable ?">
        <p className={s.dialogueTexte}>
          Un mémoire proche existe déjà : « {revue?.doublon?.theme} » ({revue?.doublon?.annee}). Publiez seulement s'il
          s'agit bien d'un travail différent.
        </p>
        <div className={s.actions}>
          <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDialogue('comparer')}>
            Comparer
          </button>
          <button type="button" className={`${s.btn} ${s.btnPrincipal}`} onClick={() => publier(true)} disabled={occupe}>
            {action === 'publier' && <Loader size={18} className={s.tourne} aria-hidden />}
            Publier quand même
          </button>
        </div>
      </Dialogue>

      <Dialogue ouvert={dialogue === 'refuser'} onFermer={() => setDialogue(null)} titre="Refuser cette fiche ?">
        <p className={s.dialogueTexte}>
          La fiche quittera la file de revue et ne sera pas publiée. Le motif est conservé dans l'historique.
        </p>
        <div className={s.champ} style={{ marginTop: 16 }}>
          <div className={s.champLigne}>
            <label className={s.label} htmlFor="revue-motif">
              Motif (facultatif)
            </label>
          </div>
          <textarea
            id="revue-motif"
            className={s.saisie}
            rows={3}
            maxLength={500}
            placeholder="Ex. : document hors périmètre, doublon confirmé…"
            value={motif}
            onChange={(e) => setMotif(e.target.value)}
          />
        </div>
        <div className={s.actions}>
          <button type="button" className={`${s.btn} ${s.btnContour}`} onClick={() => setDialogue(null)}>
            Annuler
          </button>
          <button type="button" className={`${s.btn} ${s.btnDangerPlein}`} onClick={refuser} disabled={occupe}>
            {action === 'refuser' && <Loader size={18} className={s.tourne} aria-hidden />}
            Refuser la fiche
          </button>
        </div>
      </Dialogue>
    </div>
  )
}

function Legende() {
  return (
    <div className={r.legende}>
      <span className={r.legendeTitre}>Légende :</span>
      {Object.keys(ETATS).map((etat) => {
        const { libelle, icone: Icone, classe } = ETATS[etat]
        return (
          <span key={etat} className={`${s.pastille} ${classe}`}>
            <Icone size={14} aria-hidden />
            {libelle}
          </span>
        )
      })}
    </div>
  )
}

function Confiance({ valeur }) {
  const texte = valeur.toFixed(2).replace('.', ',')
  return (
    <div className={r.confiance}>
      <div className={r.confianceLigne}>
        <span className={s.label}>
          Indice de confiance
        </span>
        <div className={r.jauge} aria-hidden>
          <div className={r.jaugeRemplie} style={{ width: `${Math.round(valeur * 100)}%` }} />
        </div>
        <strong>{texte}</strong>
      </div>
      <p className={r.confianceAide}>Aide à la revue, pas une décision : la fiche reste à vérifier.</p>
    </div>
  )
}

function Comparaison({ proposee, existant }) {
  const affFiliere = (code) => proposee.filieres.find((f) => f.code === code)?.libelle
  const lignes = [
    ['Thème', proposee.theme, existant.theme],
    ['Auteurs', proposee.auteurs.join(', '), existant.auteurs.join(', ')],
    ['Encadrants', proposee.encadrants.join(', '), existant.encadrants.join(', ')],
    ['Année', proposee.annee ?? '', existant.annee ?? ''],
    ['Filière', affFiliere(proposee.filiere) ?? '', existant.filiere?.libelle ?? ''],
    ['Résumé', proposee.resume, existant.resume],
  ]
  const normaliser = (v) =>
    String(v)
      .normalize('NFD')
      .replace(/[̀-ͯ]/g, '')
      .toLowerCase()
      .trim()
  return (
    <div className={r.tableau}>
      <table>
        <thead>
          <tr>
            <th scope="col">
              <span className={s.masque}>Champ</span>
            </th>
            <th scope="col">Fiche en revue</th>
            <th scope="col">Mémoire existant</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map(([libelle, a, b]) => {
            const identique = a !== '' && normaliser(a) === normaliser(b)
            return (
              <tr key={libelle} className={identique ? r.identique : undefined}>
                <th scope="row">{libelle}</th>
                <td>{a || <span className={r.absent}>Vide</span>}</td>
                <td>
                  {b || <span className={r.absent}>Vide</span>}
                  {identique && <span className={s.masque}> (identique)</span>}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className={s.note}>Les lignes surlignées sont identiques dans les deux fiches.</p>
    </div>
  )
}
