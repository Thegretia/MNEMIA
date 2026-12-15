// Client HTTP de l'API (préfixe /api, redirigé vers le backend en développement).
export class ErreurApi extends Error {
  constructor(statut, detail) {
    super(detail.message)
    this.statut = statut
    this.detail = detail
  }

  get code() {
    return this.detail.code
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

export async function api(chemin, { json, headers, ...options } = {}) {
  const entetes = new Headers(headers)
  if (json !== undefined) entetes.set('Content-Type', 'application/json')
  const jeton = lireJeton()
  if (jeton) entetes.set('Authorization', `Bearer ${jeton}`)

  let reponse
  try {
    reponse = await fetch(`/api${chemin}`, {
      ...options,
      headers: entetes,
      body: json !== undefined ? JSON.stringify(json) : options.body,
    })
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
