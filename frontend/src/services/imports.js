import { api } from './client.js'

export const TAILLE_MAX_MO = 50
export const EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png']

export const importsApi = {
  dernierLot: () => api('/imports/latest'),
  deposer: (fichiers) => {
    const corps = new FormData()
    fichiers.forEach((f) => corps.append('files', f))
    return api('/imports', { method: 'POST', body: corps })
  },
  relancer: (id) => api(`/imports/files/${id}/retry`, { method: 'POST' }),
}

// Mêmes règles que le serveur, pour refuser tout de suite un fichier évident
// (le serveur reste l'autorité). Renvoie le motif du rejet, ou null.
export function controlerFichier(fichier) {
  const point = fichier.name.lastIndexOf('.')
  const ext = point >= 0 ? fichier.name.slice(point).toLowerCase() : ''
  if (!EXTENSIONS.includes(ext)) return 'format non autorisé : PDF, JPG ou PNG uniquement'
  if (fichier.size === 0) return 'fichier vide'
  if (fichier.size > TAILLE_MAX_MO * 1024 * 1024) return `dépasse ${TAILLE_MAX_MO} Mo`
  return null
}
