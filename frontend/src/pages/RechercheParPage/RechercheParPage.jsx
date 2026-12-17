import { useEffect, useRef, useState } from 'react'
import { ArrowRight, FileSearch, FileText, ImagePlus, LoaderCircle, Search, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ApiError, rechercherMemoires, rechercherParPage } from '../../services/api.js'
import styles from './RechercheParPage.module.css'

const formatsAcceptes = new Set(['image/jpeg', 'image/png', 'image/webp', 'application/pdf'])
const extensionsAcceptees = /\.(jpe?g|png|webp|pdf)$/i

function estUnFormatAccepte(file) {
  return formatsAcceptes.has(file.type) || (!file.type && extensionsAcceptees.test(file.name))
}

function libellePersonnes(personnes) {
  if (Array.isArray(personnes)) return personnes.filter(Boolean).join(', ')
  return personnes || ''
}

function CarteMemoire({ memoire, etiquette }) {
  if (!memoire?.id) return null

  return (
    <Link className={styles.carteMemoire} to={`/memoires/${encodeURIComponent(memoire.id)}`}>
      <span className={styles.carteIcone} aria-hidden="true"><FileText size={20} /></span>
      <span className={styles.carteContenu}>
        {etiquette && <span className={styles.etiquette}>{etiquette}</span>}
        <strong>{memoire.titre || 'Mémoire sans titre'}</strong>
        <span className={styles.carteMeta}>
          {[libellePersonnes(memoire.auteurs), memoire.annee, memoire.filiere].filter(Boolean).join(' · ')}
        </span>
      </span>
      <ArrowRight size={18} aria-hidden="true" />
    </Link>
  )
}

export default function RechercheParPage() {
  const inputRef = useRef(null)
  const [fichier, setFichier] = useState(null)
  const [apercu, setApercu] = useState('')
  const [survolDepot, setSurvolDepot] = useState(false)
  const [erreurFichier, setErreurFichier] = useState('')
  const [etatRecherche, setEtatRecherche] = useState('repos')
  const [memoirePrincipale, setMemoirePrincipale] = useState(null)
  const [travauxProches, setTravauxProches] = useState([])
  const [terme, setTerme] = useState('')
  const [etatMotsCles, setEtatMotsCles] = useState('repos')
  const [resultatsMotsCles, setResultatsMotsCles] = useState([])

  useEffect(() => {
    if (!fichier) {
      setApercu('')
      return undefined
    }

    const url = URL.createObjectURL(fichier)
    setApercu(url)
    return () => URL.revokeObjectURL(url)
  }, [fichier])

  function choisirFichier(file) {
    if (!file) return
    setMemoirePrincipale(null)
    setTravauxProches([])
    setEtatRecherche('repos')
    setErreurFichier('')
    setEtatMotsCles('repos')
    setResultatsMotsCles([])

    if (!estUnFormatAccepte(file)) {
      setFichier(null)
      setErreurFichier('Choisis une image JPG, PNG, WebP ou un PDF.')
      if (inputRef.current) inputRef.current.value = ''
      return
    }

    setFichier(file)
  }

  function retirerFichier() {
    setFichier(null)
    setEtatRecherche('repos')
    setMemoirePrincipale(null)
    setTravauxProches([])
    setErreurFichier('')
    if (inputRef.current) inputRef.current.value = ''
  }

  async function lancerRecherche(event) {
    event.preventDefault()
    if (!fichier || etatRecherche === 'chargement') return

    setEtatRecherche('chargement')
    setMemoirePrincipale(null)
    setTravauxProches([])

    try {
      const resultat = await rechercherParPage(fichier)
      if (resultat?.statut === 'illisible') {
        setEtatRecherche('illisible')
      } else if (!resultat?.meilleur_resultat) {
        setEtatRecherche('aucun')
      } else {
        setMemoirePrincipale(resultat.meilleur_resultat)
        setTravauxProches(Array.isArray(resultat.travaux_proches) ? resultat.travaux_proches : [])
        setEtatRecherche('resultats')
      }
    } catch (error) {
      setEtatRecherche(error instanceof ApiError && error.code === 'PAGE_ILLISIBLE' ? 'illisible' : 'indisponible')
    }
  }

  async function chercherParMots(event) {
    event.preventDefault()
    const requete = terme.trim()
    if (!requete || etatMotsCles === 'chargement') return

    setEtatMotsCles('chargement')
    setResultatsMotsCles([])
    try {
      const memoires = await rechercherMemoires(requete)
      setResultatsMotsCles(memoires)
      setEtatMotsCles(memoires.length ? 'resultats' : 'aucun')
    } catch {
      setEtatMotsCles('indisponible')
    }
  }

  function gererDepot(event) {
    event.preventDefault()
    setSurvolDepot(false)
    choisirFichier(event.dataTransfer.files?.[0])
  }

  function gererToucheDepot(event) {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      inputRef.current?.click()
    }
  }

  const estPdf = fichier?.type === 'application/pdf' || fichier?.name.toLowerCase().endsWith('.pdf')

  return (
    <section className={styles.page}>
      <div className={styles.entete}>
        <div>
          <p className={styles.surtitre}>Explorer les archives</p>
          <h1>Retrouver un mémoire à partir d’une page</h1>
          <p className={styles.introduction}>
            Dépose une page numérisée pour retrouver le mémoire correspondant et des travaux proches.
          </p>
        </div>
        <span className={styles.iconeEntete} aria-hidden="true"><FileSearch size={26} /></span>
      </div>

      <form className={styles.panneauDepot} onSubmit={lancerRecherche}>
        <div
          className={`${styles.zoneDepot} ${survolDepot ? styles.zoneActive : ''} ${fichier ? styles.zoneAvecFichier : ''}`}
          role="button"
          tabIndex={0}
          aria-label="Choisir une image ou un PDF d’une page"
          onClick={() => inputRef.current?.click()}
          onKeyDown={gererToucheDepot}
          onDragOver={(event) => { event.preventDefault(); setSurvolDepot(true) }}
          onDragLeave={() => setSurvolDepot(false)}
          onDrop={gererDepot}
        >
          <input
            ref={inputRef}
            className={styles.inputFichier}
            type="file"
            accept="image/jpeg,image/png,image/webp,application/pdf,.jpg,.jpeg,.png,.webp,.pdf"
            onClick={(event) => event.stopPropagation()}
            onChange={(event) => {
              choisirFichier(event.target.files?.[0])
              event.target.value = ''
            }}
            aria-label="Sélectionner une image ou un PDF"
          />
          <span className={styles.iconeDepot} aria-hidden="true"><ImagePlus size={25} /></span>
          <strong>{fichier ? fichier.name : 'Dépose une page ici'}</strong>
          <span className={styles.aideDepot}>ou clique pour parcourir · JPG, PNG, WebP ou PDF</span>
          {fichier && (
            <span className={styles.metaFichier}>
              {(fichier.size / (1024 * 1024)).toFixed(1)} Mo · fichier utilisé pour cette recherche seulement
            </span>
          )}
          {erreurFichier && <span className={styles.erreurFichier} role="alert">{erreurFichier}</span>}
        </div>

        {fichier && apercu && (
          <div className={styles.apercu}>
            <div className={styles.apercuEntete}>
              <span>Aperçu de la page</span>
              <button className={styles.boutonRetirer} type="button" onClick={retirerFichier}>
                <X size={16} aria-hidden="true" /> Retirer
              </button>
            </div>
            {estPdf ? (
              <iframe className={styles.apercuPdf} src={apercu} title="Aperçu du PDF déposé" />
            ) : (
              <img className={styles.apercuImage} src={apercu} alt="Aperçu de la page déposée" />
            )}
          </div>
        )}

        <div className={styles.actionsDepot}>
          <p>Le fichier déposé n’est pas ajouté au catalogue.</p>
          <button className={styles.boutonPrincipal} type="submit" disabled={!fichier || etatRecherche === 'chargement'}>
            {etatRecherche === 'chargement' ? <LoaderCircle className={styles.iconeChargement} size={18} /> : <Search size={18} />}
            {etatRecherche === 'chargement' ? 'Recherche…' : 'Rechercher le mémoire'}
          </button>
        </div>
      </form>

      {etatRecherche === 'illisible' && (
        <div className={styles.message} role="alert">
          <strong>La page est difficile à lire.</strong>
          <span>Dépose une image plus nette ou un scan avec davantage de contraste.</span>
        </div>
      )}

      {etatRecherche === 'indisponible' && (
        <div className={styles.message} role="alert">
          <strong>La recherche par page est momentanément indisponible.</strong>
          <span>Tu peux essayer la recherche par mots-clés ci-dessous.</span>
        </div>
      )}

      {etatRecherche === 'aucun' && (
        <div className={styles.message} role="status">
          <strong>Aucun mémoire correspondant n’a été trouvé.</strong>
          <span>Essaie une recherche par mots-clés.</span>
        </div>
      )}

      {etatRecherche === 'resultats' && memoirePrincipale && (
        <section className={styles.resultats} aria-labelledby="titre-resultats">
          <div className={styles.titreSection}>
            <div>
              <p className={styles.surtitre}>Résultat le plus proche</p>
              <h2 id="titre-resultats">Mémoire correspondant</h2>
            </div>
          </div>
          <CarteMemoire memoire={memoirePrincipale} etiquette="Correspondance principale" />
          {travauxProches.length > 0 && (
            <div className={styles.proches}>
              <h3>Travaux proches</h3>
              {travauxProches.map((memoire) => <CarteMemoire key={memoire.id} memoire={memoire} />)}
            </div>
          )}
        </section>
      )}

      {(etatRecherche === 'aucun' || etatRecherche === 'indisponible') && (
        <section className={styles.rechercheMots} aria-labelledby="titre-mots-cles">
          <div>
            <p className={styles.surtitre}>Autre méthode</p>
            <h2 id="titre-mots-cles">Recherche par mots-clés</h2>
          </div>
          <form className={styles.formulaireMots} onSubmit={chercherParMots}>
            <label className={styles.champMots}>
              <Search size={18} aria-hidden="true" />
              <input
                type="search"
                value={terme}
                onChange={(event) => setTerme(event.target.value)}
                placeholder="Thème, auteur, filière…"
                aria-label="Mots-clés de recherche"
              />
            </label>
            <button className={styles.boutonSecondaire} type="submit" disabled={!terme.trim() || etatMotsCles === 'chargement'}>
              {etatMotsCles === 'chargement' ? 'Recherche…' : 'Chercher'}
            </button>
          </form>
          {etatMotsCles === 'aucun' && <p className={styles.noteEtat}>Aucun résultat pour ces mots-clés.</p>}
          {etatMotsCles === 'indisponible' && <p className={styles.noteEtat} role="alert">Le catalogue est momentanément indisponible.</p>}
          {etatMotsCles === 'resultats' && (
            <div className={styles.listeResultatsMots}>
              {resultatsMotsCles.map((memoire) => <CarteMemoire key={memoire.id} memoire={memoire} />)}
            </div>
          )}
        </section>
      )}
    </section>
  )
}
