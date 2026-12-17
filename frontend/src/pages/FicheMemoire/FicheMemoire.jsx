import { useEffect, useState } from 'react'
import { ArrowLeft, BookOpen, MessageCircle, Plus, ShieldAlert } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, obtenirMemoire } from '../../services/api.js'
import styles from './FicheMemoire.module.css'

function ListeNoms({ noms }) {
  if (Array.isArray(noms)) return noms.filter(Boolean).join(', ')
  return noms || ''
}

function AssistantFlottant() {
  const [ouvert, setOuvert] = useState(false)

  return (
    <div className={styles.assistant}>
      {ouvert && (
        <div className={styles.assistantPanneau} role="status">
          <strong>Assistant MNEMIA</strong>
          <p>L’assistant conversationnel sera disponible dans l’offre Plus.</p>
        </div>
      )}
      <button
        className={styles.assistantBouton}
        type="button"
        aria-label={ouvert ? 'Fermer l’assistant' : 'Ouvrir l’assistant MNEMIA Plus'}
        aria-expanded={ouvert}
        onClick={() => setOuvert((value) => !value)}
      >
        {ouvert ? <Plus className={styles.iconeFermer} size={20} /> : <MessageCircle size={22} />}
        <span>Plus</span>
      </button>
    </div>
  )
}

function EtatPage({ titre, texte, action }) {
  return (
    <section className={styles.etatPage} role="status">
      <span className={styles.etatIcone} aria-hidden="true"><ShieldAlert size={24} /></span>
      <h1>{titre}</h1>
      <p>{texte}</p>
      {action}
    </section>
  )
}

export default function FicheMemoire() {
  const { id } = useParams()
  const [etat, setEtat] = useState('chargement')
  const [memoire, setMemoire] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    setEtat('chargement')
    setMemoire(null)

    obtenirMemoire(id, { signal: controller.signal })
      .then((resultat) => {
        if (resultat?.confidentiel || resultat?.sous_embargo) {
          setEtat('refuse')
          return
        }
        setMemoire(resultat)
        setEtat('pret')
      })
      .catch((error) => {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.status === 403) setEtat('refuse')
        else if (error instanceof ApiError && error.status === 404) setEtat('introuvable')
        else setEtat('indisponible')
      })

    return () => controller.abort()
  }, [id])

  if (etat === 'chargement') {
    return <p className={styles.chargement} role="status">Chargement de la fiche mémoire…</p>
  }

  if (etat === 'refuse') {
    return (
      <EtatPage
        titre="Accès refusé"
        texte="Ce mémoire est confidentiel ou placé sous embargo. Son contenu n’est pas disponible pour ce compte."
        action={<Link className={styles.lienRetour} to="/catalogue"><ArrowLeft size={17} /> Retour au catalogue</Link>}
      />
    )
  }

  if (etat === 'introuvable') {
    return (
      <EtatPage
        titre="Mémoire introuvable"
        texte="Cette fiche n’existe pas ou n’est plus publiée dans le catalogue."
        action={<Link className={styles.lienRetour} to="/catalogue"><ArrowLeft size={17} /> Retour au catalogue</Link>}
      />
    )
  }

  if (etat === 'indisponible' || !memoire) {
    return (
      <EtatPage
        titre="Fiche momentanément indisponible"
        texte="La fiche n’a pas pu être chargée. Réessaie dans quelques instants."
        action={<button className={styles.boutonSimple} type="button" onClick={() => window.location.reload()}>Réessayer</button>}
      />
    )
  }

  const peutLirePdf = memoire.acces_pdf === true

  return (
    <article className={styles.page}>
      <Link className={styles.retour} to="/catalogue"><ArrowLeft size={17} /> Retour au catalogue</Link>
      <header className={styles.entete}>
        <div>
          <p className={styles.surtitre}>Fiche mémoire</p>
          <h1>{memoire.titre || memoire.theme || 'Mémoire sans titre'}</h1>
          {memoire.theme && memoire.titre && memoire.theme !== memoire.titre && (
            <p className={styles.theme}>{memoire.theme}</p>
          )}
        </div>
        {peutLirePdf ? (
          <Link className={styles.boutonPdf} to={`/memoires/${encodeURIComponent(id)}/lecture`}>
            <BookOpen size={18} aria-hidden="true" /> Lire le PDF
          </Link>
        ) : (
          <span className={styles.pdfIndisponible} title="Le droit de lecture du PDF n’est pas accordé">
            <ShieldAlert size={17} aria-hidden="true" /> PDF non accessible
          </span>
        )}
      </header>

      <dl className={styles.grilleMeta}>
        <div className={styles.champMeta}>
          <dt>Auteurs</dt>
          <dd>{ListeNoms({ noms: memoire.auteurs }) || 'Non renseigné'}</dd>
        </div>
        <div className={styles.champMeta}>
          <dt>Encadrants</dt>
          <dd>{ListeNoms({ noms: memoire.encadrants }) || 'Non renseigné'}</dd>
        </div>
        <div className={styles.champMeta}>
          <dt>Année</dt>
          <dd>{memoire.annee || 'Non renseignée'}</dd>
        </div>
        <div className={styles.champMeta}>
          <dt>Filière</dt>
          <dd>{memoire.filiere || 'Non renseignée'}</dd>
        </div>
      </dl>

      <section className={styles.sectionResume} aria-labelledby="titre-resume">
        <p className={styles.surtitre}>À propos</p>
        <h2 id="titre-resume">Résumé</h2>
        {memoire.resume ? (
          <p className={styles.resume}>{memoire.resume}</p>
        ) : (
          <p className={styles.resumeAbsent}>Aucun résumé n’est enregistré pour ce mémoire.</p>
        )}
        <p className={styles.sourceResume}>Résumé fourni avec les métadonnées du mémoire; aucun texte n’est inventé s’il est absent.</p>
      </section>

      {!peutLirePdf && (
        <p className={styles.notePdf}>
          La fiche est consultable, mais ton compte ne dispose pas du droit de lecture du PDF.
        </p>
      )}

      <AssistantFlottant />
    </article>
  )
}
