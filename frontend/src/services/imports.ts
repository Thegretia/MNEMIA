import { api, ApiError, isMissingRoute } from '../api/client'

export type StatutImport = 'recu' | 'en_attente' | 'en_cours' | 'termine' | 'non_reconnu' | 'echoue'

export type FichierImporte = {
  /** Identifiant du traitement (job) côté serveur : c'est lui qu'on relance. */
  id: number | string
  filename: string
  size_bytes: number
  status: StatutImport
  progress: number
  message: string
  memoire_id: number | string | null
}

export type FichierRefuse = { filename: string; reason: string }

export type Lot = {
  id: number | string
  created_at: string
  total: number
  finished: boolean
  counts: Record<StatutImport, number>
  rejected: FichierRefuse[]
  files: FichierImporte[]
}

/** Limites du serveur (MAX_UPLOAD_BYTES, MAX_IMPORT_FILES_PER_BATCH). */
export const TAILLE_MAX_MO = 50
export const FICHIERS_MAX_PAR_LOT = 20
/** Le serveur n'accepte que des PDF. */
export const EXTENSIONS = ['.pdf']

// Format renvoyé par le backend (backend/schemas/imports.py).
type EtatJob = 'queued' | 'running' | 'succeeded' | 'not_recognized' | 'failed' | 'cancelled'
type FichierServeur = {
  job_id: string
  document_id: string
  memory_id: string | null
  filename: string
  document_status: 'received' | 'ready' | 'rejected' | 'archived'
  status: EtatJob
  progress: number
  pdf_pages: number | null
  error_code: string | null
  error_message: string | null
}
type LotServeur = {
  id: string
  status: 'queued' | 'running' | 'completed' | 'completed_with_errors' | 'failed' | 'cancelled'
  total_files: number
  created_at: string
  files: FichierServeur[]
}

const ETATS: Record<EtatJob, StatutImport> = {
  queued: 'en_attente',
  running: 'en_cours',
  succeeded: 'termine',
  not_recognized: 'non_reconnu',
  failed: 'echoue',
  cancelled: 'echoue',
}
const LOT_TERMINE = ['completed', 'completed_with_errors', 'failed', 'cancelled']

// Le serveur n'a pas de route « dernier lot » : on garde l'identifiant du dernier envoi
// (et la taille des fichiers, que le serveur ne renvoie pas) dans ce navigateur.
const MEMO = 'mnemia_dernier_import'
type Memo = { id: string; tailles: Record<string, number> }

function lireMemo(): Memo | null {
  try {
    const brut = localStorage.getItem(MEMO)
    return brut ? (JSON.parse(brut) as Memo) : null
  } catch {
    return null
  }
}

function ecrireMemo(memo: Memo | null) {
  try {
    if (memo) localStorage.setItem(MEMO, JSON.stringify(memo))
    else localStorage.removeItem(MEMO)
  } catch {
    /* stockage indisponible : le suivi s'arrêtera au rechargement */
  }
}

// « Seuls les fichiers PDF sont acceptés. » → « seuls les fichiers PDF sont acceptés »
const motif = (texte: string | null) => {
  const t = (texte ?? 'fichier refusé').trim().replace(/[.。]+$/, '')
  return t.charAt(0).toLowerCase() + t.slice(1)
}

function versLot(serveur: LotServeur, tailles: Record<string, number>): Lot {
  const rejected: FichierRefuse[] = []
  const files: FichierImporte[] = []
  for (const f of serveur.files) {
    // PDF refusé au contrôle (format, taille…) : il ne peut pas être relancé, il faut le renvoyer.
    if (f.document_status === 'rejected') {
      rejected.push({ filename: f.filename, reason: motif(f.error_message) })
      continue
    }
    const status = ETATS[f.status] ?? 'echoue'
    files.push({
      id: f.job_id,
      filename: f.filename,
      size_bytes: tailles[f.filename] ?? 0,
      status,
      progress: f.progress,
      message: status === 'echoue' || status === 'non_reconnu' ? (f.error_message ?? '') : '',
      memoire_id: f.memory_id,
    })
  }
  const counts: Record<StatutImport, number> = { recu: 0, en_attente: 0, en_cours: 0, termine: 0, non_reconnu: 0, echoue: 0 }
  files.forEach((f) => (counts[f.status] += 1))
  const date = new Date(serveur.created_at)
  return {
    id: serveur.id,
    created_at: Number.isNaN(date.getTime()) ? serveur.created_at : date.toISOString(),
    total: files.length,
    finished: LOT_TERMINE.includes(serveur.status),
    counts,
    rejected,
    files,
  }
}

// Une route encore absente du serveur : le dire clairement au lieu d'afficher une erreur vague.
async function appel<T>(chemin: string, init?: RequestInit): Promise<T> {
  try {
    return await api<T>(chemin, init)
  } catch (err) {
    if (!isMissingRoute(err)) throw err
    throw new ApiError(501, { code: 'not_implemented', message: "L'import n'est pas encore disponible côté serveur." })
  }
}

function nouvelleCle() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

const IMPORTS = '/v1/staff/imports'

export const importsApi = {
  /** Dernier lot envoyé depuis ce navigateur, ou null. */
  dernierLot: async (): Promise<Lot | null> => {
    const memo = lireMemo()
    if (!memo) return null
    try {
      return versLot(await api<LotServeur>(`${IMPORTS}/${memo.id}`), memo.tailles)
    } catch (err) {
      // Lot effacé ou envoyé par un autre compte : on repart de zéro.
      if (err instanceof ApiError && err.status === 404) {
        ecrireMemo(null)
        return null
      }
      throw err
    }
  },
  deposer: async (fichiers: File[]): Promise<Lot> => {
    if (fichiers.length > FICHIERS_MAX_PAR_LOT) {
      throw new ApiError(413, { code: 'too_many_files', message: `Un lot accepte au plus ${FICHIERS_MAX_PAR_LOT} fichiers.` })
    }
    const corps = new FormData()
    fichiers.forEach((f) => corps.append('files', f))
    const lot = await appel<LotServeur>(`${IMPORTS}/batch`, {
      method: 'POST',
      body: corps,
      headers: { 'Idempotency-Key': nouvelleCle() },
    })
    const tailles = Object.fromEntries(fichiers.map((f) => [f.name, f.size]))
    ecrireMemo({ id: lot.id, tailles })
    return versLot(lot, tailles)
  },
  /** Relance un fichier en échec technique ; renvoie le lot à jour. */
  relancer: async (id: number | string): Promise<Lot> => {
    const lot = await appel<LotServeur>(`${IMPORTS}/jobs/${id}/retry`, { method: 'POST' })
    return versLot(lot, lireMemo()?.tailles ?? {})
  },
}

// Mêmes règles que le serveur, pour refuser tout de suite un fichier évident
// (le serveur reste l'autorité). Renvoie le motif du rejet, ou null.
export function controlerFichier(fichier: File): string | null {
  const point = fichier.name.lastIndexOf('.')
  const ext = point >= 0 ? fichier.name.slice(point).toLowerCase() : ''
  if (!EXTENSIONS.includes(ext)) return 'format non autorisé : PDF uniquement'
  if (fichier.size === 0) return 'fichier vide'
  if (fichier.size > TAILLE_MAX_MO * 1024 * 1024) return `dépasse ${TAILLE_MAX_MO} Mo`
  return null
}
