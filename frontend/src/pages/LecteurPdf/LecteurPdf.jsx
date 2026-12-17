import { useEffect, useState } from 'react'
import { ArrowLeft, ShieldAlert } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, obtenirMemoire, urlPdfMemoire } from '../../services/api.js'
import styles from './LecteurPdf.module.css'

export default function LecteurPdf() {
  const { id } = useParams()
  const [etat, setEtat] = useState('chargement')
  const [memoire, setMemoire] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    setEtat('chargement')
    setMemoire(null)

    obtenirMemoire(id, { signal: controller.signal })
      .then((resultat) => {
        if (resultat?.confidentiel || resultat?.sous_embargo || resultat?.acces_pdf !== true) {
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
    return <p className={styles.message} role="status">Vérification de tes droits…</p>
  }

  if (etat !== 'pret' || !memoire) {
    const refuse = etat === 'refuse'
    const titre = refuse ? 'Accès refusé' : etat === 'introuvable' ? 'Mémoire introuvable' : 'Lecteur PDF indisponible'
    const texte = refuse
      ? 'Ce mémoire est confidentiel, sous embargo ou ton compte ne dispose pas du droit de lecture.'
      : etat === 'introuvable'
        ? 'Cette fiche n’existe pas ou n’est plus publiée.'
        : 'Le lecteur n’a pas pu vérifier les droits de lecture. Réessaie dans quelques instants.'

    return (
      <section className={styles.etat} role="status">
        <ShieldAlert size={26} aria-hidden="true" />
        <h1>{titre}</h1>
        <p>{texte}</p>
        <Link to={`/memoires/${encodeURIComponent(id)}`}><ArrowLeft size={17} /> Retour à la fiche</Link>
      </section>
    )
  }

  return (
    <section className={styles.page}>
      <header className={styles.entete}>
        <div>
          <Link to={`/memoires/${encodeURIComponent(id)}`}><ArrowLeft size={17} /> Retour à la fiche</Link>
          <h1>{memoire.titre || 'Lecteur PDF'}</h1>
        </div>
        <p>Lecture seule</p>
      </header>
      <iframe
        className={styles.lecteur}
        src={urlPdfMemoire(id)}
        title={`Document PDF : ${memoire.titre || 'mémoire'}`}
      />
    </section>
  )
}
