import { AlertTriangle, Check, FileUp, FileX, Loader, Pencil, RefreshCw, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type DragEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { StatutFichier } from '../../components/Pastilles'
import { ApiError } from '../../api/client'
import { controlerFichier, importsApi, type FichierImporte, type FichierRefuse, type Lot } from '../../services/imports'
import { MEMOIRES_CHANGES } from '../../services/memoires'

const plur = (n: number, un: string, plusieurs: string) => `${n} ${n > 1 ? plusieurs : un}`
const messageDe = (e: unknown, defaut: string) => (e instanceof ApiError ? e.message : defaut)

function formatTaille(octets: number) {
  if (octets < 1024 * 1024) return `${Math.max(1, Math.round(octets / 1024)).toLocaleString('fr-FR')} Ko`
  return `${(octets / (1024 * 1024)).toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} Mo`
}

function formatDate(iso: string) {
  const date = new Date(iso.endsWith('Z') ? iso : `${iso}Z`)
  return date.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
}

export default function Import() {
  const [lot, setLot] = useState<Lot | null>(null)
  const [chargement, setChargement] = useState(true)
  const [refusesLocaux, setRefusesLocaux] = useState<FichierRefuse[]>([])
  const [envoiEnCours, setEnvoiEnCours] = useState(false)
  const [survol, setSurvol] = useState(false)
  const [erreur, setErreur] = useState<string | null>(null)
  const [notification, setNotification] = useState<string | null>(null)
  const champ = useRef<HTMLInputElement>(null)
  const etaitEnCours = useRef(false)

  const appliquer = useCallback((nouveau: Lot | null) => {
    setLot(nouveau)
    const enCours = !!nouveau && !nouveau.finished
    if (etaitEnCours.current && nouveau?.finished) {
      // Notification de fin d'import (l'e-mail part côté serveur).
      const ok = nouveau.counts.termine
      const aReprendre = nouveau.counts.echoue + nouveau.counts.non_reconnu
      setNotification(
        `Import terminé : ${plur(ok, 'fiche à vérifier', 'fiches à vérifier')}` +
          (aReprendre ? `, ${plur(aReprendre, 'fichier à reprendre', 'fichiers à reprendre')}` : '') +
          '.',
      )
      window.dispatchEvent(new Event(MEMOIRES_CHANGES))
    }
    etaitEnCours.current = enCours
  }, [])

  useEffect(() => {
    importsApi
      .dernierLot()
      .then(appliquer)
      .catch((e) => setErreur(messageDe(e, "Impossible de charger le dernier import.")))
      .finally(() => setChargement(false))
  }, [appliquer])

  // Suivi en direct tant que le lot n'est pas terminé (dépend d'un booléen : la minuterie n'est pas recréée à chaque tour).
  const suivre = !!lot && !lot.finished
  useEffect(() => {
    if (!suivre) return undefined
    const minuterie = setInterval(() => {
      importsApi.dernierLot().then(appliquer).catch(() => {
        /* on réessaie au prochain tour */
      })
    }, 1500)
    return () => clearInterval(minuterie)
  }, [suivre, appliquer])

  async function envoyer(liste: File[]) {
    if (!liste.length || envoiEnCours) return
    setErreur(null)
    setNotification(null)
    const refuses: FichierRefuse[] = []
    const acceptes: File[] = []
    liste.forEach((f) => {
      const motif = controlerFichier(f)
      if (motif) refuses.push({ filename: f.name, reason: motif })
      else acceptes.push(f)
    })
    setRefusesLocaux(refuses)
    if (!acceptes.length) return
    setEnvoiEnCours(true)
    try {
      appliquer(await importsApi.deposer(acceptes))
    } catch (e) {
      setErreur(messageDe(e, "L'envoi a échoué. Réessayez."))
    } finally {
      setEnvoiEnCours(false)
      if (champ.current) champ.current.value = ''
    }
  }

  async function relancer(fichier: FichierImporte) {
    setErreur(null)
    setNotification(null)
    try {
      await importsApi.relancer(fichier.id)
      appliquer(await importsApi.dernierLot())
    } catch (e) {
      setErreur(messageDe(e, 'Relance impossible.'))
    }
  }

  function deposer(e: DragEvent) {
    e.preventDefault()
    setSurvol(false)
    envoyer(Array.from(e.dataTransfer.files))
  }

  // Refus du dernier envoi : contrôle local d'abord, puis refus du serveur pour le lot.
  const refuses = [...refusesLocaux, ...(lot?.rejected ?? [])].filter(
    (r, i, tous) => tous.findIndex((x) => x.filename === r.filename && x.reason === r.reason) === i,
  )

  const c = lot?.counts
  const pastilles: [classe: string, icone: ReactNode, texte: string][] = []
  if (c) {
    if (c.termine) pastilles.push(['ok', <Check key="i" size={15} aria-hidden />, plur(c.termine, 'terminé', 'terminés')])
    if (c.en_cours) pastilles.push(['cours', <Loader key="i" size={15} className="tourne" aria-hidden />, `${c.en_cours} en cours`])
    if (c.en_attente) pastilles.push(['attente', null, `${c.en_attente} en attente`])
    if (c.recu) pastilles.push(['attente', null, plur(c.recu, 'reçu', 'reçus')])
    if (c.non_reconnu) pastilles.push(['inconnu', <FileX key="i" size={15} aria-hidden />, plur(c.non_reconnu, 'non reconnu', 'non reconnus')])
    if (c.echoue) pastilles.push(['echec', null, plur(c.echoue, 'échoué', 'échoués')])
  }

  return (
    <>
      <p className="eyebrow">Gestion</p>
      <h2 className="titre-page">Importer des mémoires</h2>
      <p className="chapo">
        Import unitaire ou par lot. Chaque fiche créée reste « à vérifier » jusqu'à sa publication.
      </p>

      <div className="actions-page">
        <Link to="/revue/nouveau" className="btn btn--contour">
          <Pencil size={18} aria-hidden /> Saisir une fiche à la main
        </Link>
      </div>

      <section
        className={`depot ${survol ? 'depot--survol' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setSurvol(true)
        }}
        onDragLeave={() => setSurvol(false)}
        onDrop={deposer}
        aria-label="Zone de dépôt de fichiers"
      >
        <div className="depot__icone"><Upload size={26} aria-hidden /></div>
        <h2>Glissez un ou plusieurs fichiers ici</h2>
        <p>Mémoires complets au format PDF · 50 Mo maximum par fichier</p>
        <input
          ref={champ}
          type="file"
          multiple
          hidden
          accept=".pdf,application/pdf"
          onChange={(e) => envoyer(Array.from(e.target.files ?? []))}
        />
        <button type="button" className="btn btn--principal" onClick={() => champ.current?.click()} disabled={envoiEnCours}>
          {envoiEnCours ? <Loader size={18} className="tourne" aria-hidden /> : <FileUp size={18} aria-hidden />}
          {envoiEnCours ? 'Envoi en cours…' : 'Choisir des fichiers'}
        </button>
      </section>

      {erreur && (
        <div className="alerte alerte--erreur" style={{ marginTop: 14 }} role="alert">
          <AlertTriangle size={22} aria-hidden /><div>{erreur}</div>
        </div>
      )}
      {notification && (
        <div className="alerte alerte--ok" style={{ marginTop: 14 }} role="status">
          <Check size={22} aria-hidden /><div>{notification}</div>
        </div>
      )}

      {chargement && <div className="squelette" style={{ marginTop: 16 }} aria-hidden />}

      {!chargement && (lot || refuses.length > 0) && (
        <section className="lot" aria-live="polite">
          {lot && lot.total > 0 && (
            <>
              <h2>Lot du {formatDate(lot.created_at)} · {plur(lot.total, 'fichier', 'fichiers')}</h2>
              <p className="lot__chapo">Un échec n'arrête pas le lot. Vous recevrez un e-mail à la fin de l'import.</p>
              <div className="pastilles">
                {pastilles.map(([classe, icone, texte]) => (
                  <span key={texte} className={`pastille pastille--${classe}`}>{icone}{texte}</span>
                ))}
              </div>
            </>
          )}

          {refuses.length > 0 && (
            <div className="alerte alerte--erreur refuses" role="alert">
              <FileX size={22} aria-hidden />
              <div>
                {refuses.length === 1 ? (
                  <>1 fichier refusé au contrôle : {refuses[0].filename} ({refuses[0].reason}).</>
                ) : (
                  <>
                    {refuses.length} fichiers refusés au contrôle :
                    <ul>
                      {refuses.map((r) => <li key={r.filename + r.reason}>{r.filename} ({r.reason}).</li>)}
                    </ul>
                  </>
                )}
              </div>
            </div>
          )}

          {lot && lot.total > 0 && (
            <div className="fichiers">
              {lot.files.map((f) => <CarteFichier key={f.id} f={f} onRelancer={() => relancer(f)} />)}
            </div>
          )}
        </section>
      )}
    </>
  )
}

function CarteFichier({ f, onRelancer }: { f: FichierImporte; onRelancer: () => void }) {
  const avecBarre = ['termine', 'en_cours', 'en_attente', 'recu'].includes(f.status)
  const pct = f.status === 'termine' ? 100 : f.progress
  const message = f.message || (f.status === 'en_attente' ? "Dans la file d'attente" : '')
  return (
    <article className="fichier">
      <div className="fichier__haut">
        <div>
          <div className="fichier__nom">{f.filename}</div>
          <p className="fichier__taille">{formatTaille(f.size_bytes)}</p>
        </div>
        <StatutFichier statut={f.status} />
      </div>
      {avecBarre && (
        <div className="barre">
          <div
            className="barre__piste"
            role="progressbar"
            aria-valuenow={pct}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`Progression de ${f.filename}`}
          >
            <div className="barre__remplie" style={{ width: `${pct}%` }} />
          </div>
          <span className="barre__pct">{pct} %</span>
        </div>
      )}
      {message && <p className="fichier__message">{message}</p>}
      {f.status === 'termine' && f.memoire_id && (
        <Link to={`/revue/${f.memoire_id}`} className="btn btn--principal">Vérifier</Link>
      )}
      {f.status === 'non_reconnu' && (
        <Link to={f.memoire_id ? `/revue/${f.memoire_id}` : "/revue/nouveau"} className="btn btn--contour">
          <Pencil size={17} aria-hidden /> Saisir à la main
        </Link>
      )}
      {f.status === 'echoue' && (
        <button type="button" className="btn btn--contour" onClick={onRelancer}>
          <RefreshCw size={17} aria-hidden /> Relancer
        </button>
      )}
    </article>
  )
}
