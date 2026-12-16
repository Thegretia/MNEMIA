import { api } from '../api/client'

export type StatutImport = 'recu' | 'en_attente' | 'en_cours' | 'termine' | 'non_reconnu' | 'echoue'

export type FichierImporte = {
  id: number
  filename: string
  size_bytes: number
  status: StatutImport
  progress: number
  message: string
  memoire_id: number | null
}

export type FichierRefuse = { filename: string; reason: string }

export type Lot = {
  id: number
  created_at: string
  total: number
  finished: boolean
  counts: Record<StatutImport, number>
  rejected: FichierRefuse[]
  files: FichierImporte[]
}

export const TAILLE_MAX_MO = 50
export const EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png']

export const importsApi = {
  dernierLot: () => api<Lot | null>('/imports/latest'),
  deposer: (fichiers: File[]) => {
    const corps = new FormData()
    fichiers.forEach((f) => corps.append('files', f))
    return api<Lot>('/imports', { method: 'POST', body: corps })
  },
  relancer: (id: number) => api<FichierImporte>(`/imports/files/${id}/retry`, { method: 'POST' }),
}

// Mêmes règles que le serveur, pour refuser tout de suite un fichier évident
// (le serveur reste l'autorité). Renvoie le motif du rejet, ou null.
export function controlerFichier(fichier: File): string | null {
  const point = fichier.name.lastIndexOf('.')
  const ext = point >= 0 ? fichier.name.slice(point).toLowerCase() : ''
  if (!EXTENSIONS.includes(ext)) return 'format non autorisé : PDF, JPG ou PNG uniquement'
  if (fichier.size === 0) return 'fichier vide'
  if (fichier.size > TAILLE_MAX_MO * 1024 * 1024) return `dépasse ${TAILLE_MAX_MO} Mo`
  return null
}
