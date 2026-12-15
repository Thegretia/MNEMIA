import { api } from './client.js'

export const MEMOIRES_CHANGES = 'mnemia:memoires-changed'

export const memoiresApi = {
  lister: (requete) => {
    const p = new URLSearchParams()
    Object.entries(requete).forEach(([k, v]) => v !== undefined && v !== '' && p.set(k, String(v)))
    return api(`/memoires?${p}`)
  },
  references: () => api('/references'),
}
