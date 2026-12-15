// Revue (tâche 15) et modification (tâche 16) d'un mémoire.
//
// Tant que le backend n'est pas prêt, les appels sont simulés en mémoire
// (fichesMock.js). Pour utiliser la vraie API, lancer Vite avec
// VITE_API_MOCK=false. Contrat des routes : docs/api-revue-modification.md.
import { fichesMock } from './fichesMock.js'

export class ErreurApi extends Error {
  constructor(statut, detail) {
    super(detail.message)
    this.statut = statut
    this.code = detail.code
    this.champs = detail.champs ?? null
  }
}

const CLE_JETON = 'mnemia.token'

function lireJeton() {
  try {
    return localStorage.getItem(CLE_JETON)
  } catch {
    return null
  }
}

async function requete(chemin, { json, fichiers, ...options } = {}) {
  const entetes = new Headers()
  const jeton = lireJeton()
  if (jeton) entetes.set('Authorization', `Bearer ${jeton}`)

  let body
  if (fichiers) {
    body = new FormData()
    Object.entries(fichiers).forEach(([cle, valeur]) => {
      if (valeur instanceof Blob) body.append(cle, valeur)
      else if (valeur !== undefined) body.append(cle, JSON.stringify(valeur))
    })
  } else if (json !== undefined) {
    entetes.set('Content-Type', 'application/json')
    body = JSON.stringify(json)
  }

  let reponse
  try {
    reponse = await fetch(`/api${chemin}`, { ...options, headers: entetes, body })
  } catch {
    throw new ErreurApi(0, {
      code: 'network',
      message: 'Connexion perdue. Vérifiez votre connexion internet puis réessayez.',
    })
  }
  if (reponse.status === 204) return undefined

  let corps = null
  try {
    corps = await reponse.json()
  } catch {
    /* corps vide ou non JSON */
  }
  if (!reponse.ok) {
    const d = corps?.detail
    const detail =
      d && typeof d === 'object' && 'code' in d
        ? d
        : { code: 'server_error', message: 'Une erreur est survenue. Réessayez dans un instant.' }
    throw new ErreurApi(reponse.status, detail)
  }
  return corps
}

const vraieApi = {
  references: () => requete('/references'),

  // Revue
  lireRevue: (id) => requete(`/memoires/${id}/revue`),
  enregistrerBrouillon: (id, fiche) => requete(`/memoires/${id}/revue`, { method: 'PUT', json: fiche }),
  publier: (id, fiche, { confirmerDoublon = false } = {}) =>
    requete(`/memoires/${id}/publier`, { method: 'POST', json: { fiche, confirmer_doublon: confirmerDoublon } }),
  refuser: (id, motif) => requete(`/memoires/${id}/refuser`, { method: 'POST', json: { motif } }),
  creerManuellement: (fiche, pdf, { publier }) =>
    requete('/memoires', { method: 'POST', fichiers: { pdf, fiche, publier } }),

  // Modification
  lireMemoire: (id) => requete(`/memoires/${id}`),
  modifierFiche: (id, fiche) => requete(`/memoires/${id}`, { method: 'PATCH', json: fiche }),
  remplacerPdf: (id, pdf) => requete(`/memoires/${id}/pdf`, { method: 'PUT', fichiers: { pdf } }),
  modifierAcces: (id, acces, embargoJusquau) =>
    requete(`/memoires/${id}/acces`, { method: 'PUT', json: { acces, embargo_until: embargoJusquau } }),
  changerStatut: (id, action) => requete(`/memoires/${id}/${action}`, { method: 'POST' }),
}

export const SIMULATION = import.meta.env.VITE_API_MOCK !== 'false'

export const fichesApi = SIMULATION ? fichesMock(ErreurApi) : vraieApi
