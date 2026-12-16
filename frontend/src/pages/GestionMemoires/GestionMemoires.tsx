import { AlertTriangle, Loader, Pencil, Search, Upload } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Acces, StatutMemoire } from '../../components/Pastilles'
import { ApiError } from '../../api/client'
import { MEMOIRES_CHANGES, memoiresApi, type Compteurs, type Fiche, type References, type StatutFiche } from '../../services/memoires'

const ONGLETS: { cle: '' | StatutFiche; libelle: string }[] = [
  { cle: '', libelle: 'Toutes' },
  { cle: 'a_verifier', libelle: 'À vérifier' },
  { cle: 'publie', libelle: 'Publiées' },
  { cle: 'depublie', libelle: 'Dépubliées' },
  { cle: 'archive', libelle: 'Archivées' },
]
const TAILLE_PAGE = 20

export default function GestionMemoires() {
  const [params, setParams] = useSearchParams()
  const statut = params.get('statut') ?? ''
  const annee = params.get('annee') ?? ''
  const filiere = params.get('filiere') ?? ''
  const acces = params.get('acces') ?? ''
  const qUrl = params.get('q') ?? ''

  const [q, setQ] = useState(qUrl)
  const [lignes, setLignes] = useState<Fiche[]>([])
  const [total, setTotal] = useState(0)
  const [compteurs, setCompteurs] = useState<Compteurs | null>(null)
  const [page, setPage] = useState(1)
  const [chargement, setChargement] = useState(true)
  const [pageSuivante, setPageSuivante] = useState(false)
  const [erreur, setErreur] = useState<string | null>(null)
  const [refs, setRefs] = useState<References>({ filieres: [], annees: [] })
  const derniere = useRef(0)

  const definirParam = useCallback(
    (cle: string, valeur: string) => {
      setParams(
        (ancien) => {
          const n = new URLSearchParams(ancien)
          if (valeur) n.set(cle, valeur)
          else n.delete(cle)
          return n
        },
        { replace: true },
      )
    },
    [setParams],
  )

  useEffect(() => {
    memoiresApi.references().then(setRefs).catch(() => {
      /* listes de filtres vides en cas d'échec */
    })
  }, [])

  // Recherche : on attend la fin de la frappe.
  useEffect(() => {
    if (q === qUrl) return undefined
    const minuterie = setTimeout(() => definirParam('q', q.trim()), 300)
    return () => clearTimeout(minuterie)
  }, [q, qUrl, definirParam])

  const charger = useCallback(
    async (p: number) => {
      const id = ++derniere.current
      if (p === 1) setChargement(true)
      else setPageSuivante(true)
      setErreur(null)
      try {
        const r = await memoiresApi.lister({ statut, q: qUrl, annee, filiere, acces, page: p, page_size: TAILLE_PAGE })
        if (id !== derniere.current) return // une requête plus récente a pris le relais
        setLignes((old) => (p === 1 ? r.items : [...old, ...r.items]))
        setTotal(r.total)
        setCompteurs(r.counts)
        setPage(p)
      } catch (e) {
        if (id === derniere.current) setErreur(e instanceof ApiError ? e.message : 'Erreur de chargement.')
      } finally {
        if (id === derniere.current) {
          setChargement(false)
          setPageSuivante(false)
        }
      }
    },
    [statut, qUrl, annee, filiere, acces],
  )

  useEffect(() => {
    charger(1)
  }, [charger])

  // Rafraîchir si un import vient de se terminer dans cet onglet.
  useEffect(() => {
    const rafraichir = () => charger(1)
    window.addEventListener(MEMOIRES_CHANGES, rafraichir)
    return () => window.removeEventListener(MEMOIRES_CHANGES, rafraichir)
  }, [charger])

  const filtre = !!(statut || qUrl || annee || filiere || acces)

  return (
    <>
      <p className="eyebrow">Gestion</p>
      <h1 className="titre-page">Mémoires</h1>
      <p className="chapo">Toutes les fiches du catalogue, quel que soit leur statut.</p>

      <div className="actions-page">
        <Link to="/revue/nouveau" className="btn btn--contour"><Pencil size={18} aria-hidden /> Saisie manuelle</Link>
        <Link to="/import" className="btn btn--principal"><Upload size={18} aria-hidden /> Importer</Link>
      </div>

      <div className="onglets" role="tablist" aria-label="Statut des fiches">
        {ONGLETS.map((o) => (
          <button
            key={o.cle}
            type="button"
            role="tab"
            className="onglet"
            aria-selected={statut === o.cle}
            onClick={() => definirParam('statut', o.cle)}
          >
            {o.libelle}
            {o.cle && compteurs && <span className="onglet__n">{compteurs[o.cle]}</span>}
          </button>
        ))}
      </div>

      <div className="recherche">
        <Search size={20} aria-hidden />
        <input
          className="champ"
          type="search"
          placeholder="Thème, auteur, encadrant…"
          aria-label="Rechercher une fiche"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      <div className="filtres">
        <select className="champ" aria-label="Année" value={annee} onChange={(e) => definirParam('annee', e.target.value)}>
          <option value="">Toutes les années</option>
          {refs.annees.map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
        <select className="champ" aria-label="Filière" value={filiere} onChange={(e) => definirParam('filiere', e.target.value)}>
          <option value="">Toutes les filières</option>
          {refs.filieres.map((f) => <option key={f.code} value={f.code}>{f.affichage}</option>)}
        </select>
        <select className="champ" aria-label="Accès" value={acces} onChange={(e) => definirParam('acces', e.target.value)}>
          <option value="">Tous les accès</option>
          <option value="normal">Accès normal</option>
          <option value="confidentiel">Confidentiel</option>
          <option value="embargo">Sous embargo</option>
        </select>
      </div>

      {erreur && (
        <div className="alerte alerte--erreur" style={{ marginTop: 16 }} role="alert">
          <AlertTriangle size={22} aria-hidden />
          <div>
            {erreur} <button type="button" className="lien-bouton" onClick={() => charger(1)}>Réessayer</button>
          </div>
        </div>
      )}

      <div className="liste" aria-busy={chargement}>
        {chargement && !lignes.length && [0, 1, 2].map((i) => <div key={i} className="squelette" aria-hidden />)}
        {!chargement && !erreur && lignes.length === 0 && (
          <div className="vide">
            <h2>{filtre ? 'Aucune fiche ne correspond' : "Aucune fiche pour l'instant"}</h2>
            <p>{filtre ? 'Modifiez la recherche ou les filtres.' : 'Importez des mémoires ou saisissez une fiche à la main.'}</p>
            {filtre && (
              <button
                type="button"
                className="btn btn--contour"
                style={{ marginTop: 14 }}
                onClick={() => {
                  setQ('')
                  setParams({}, { replace: true })
                }}
              >
                Effacer les filtres
              </button>
            )}
          </div>
        )}
        {lignes.map((m) => <LigneMemoire key={m.id} m={m} />)}
      </div>

      {lignes.length > 0 && lignes.length < total && (
        <button type="button" className="btn btn--contour plus" onClick={() => charger(page + 1)} disabled={pageSuivante}>
          {pageSuivante && <Loader size={18} className="tourne" aria-hidden />}
          Afficher plus ({total - lignes.length} restantes)
        </button>
      )}
    </>
  )
}

function LigneMemoire({ m }: { m: Fiche }) {
  const meta = [m.auteurs.join(', ') || 'Auteur non détecté', m.annee ?? 'Année ?', m.filiere?.affichage]
    .filter(Boolean)
    .join(' · ')
  return (
    <article className="memoire">
      <h2>{m.theme || 'Sans titre (à compléter)'}</h2>
      <p className="memoire__meta">{meta}</p>
      <div className="pastilles">
        <StatutMemoire statut={m.status} />
        <Acces acces={m.acces} />
      </div>
      {m.status === 'a_verifier' ? (
        <Link to={`/revue/${m.id}`} className="btn btn--principal">Vérifier</Link>
      ) : (
        <Link to={`/memoires/${m.id}/modifier`} className="btn btn--contour">
          <Pencil size={17} aria-hidden /> Modifier
        </Link>
      )}
    </article>
  )
}
