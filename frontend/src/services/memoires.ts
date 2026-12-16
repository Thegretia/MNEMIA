import { api } from '../api/client'

export type StatutFiche = 'a_verifier' | 'publie' | 'depublie' | 'archive'
export type TypeAcces = 'normal' | 'confidentiel' | 'embargo'
export type Filiere = { code: string; libelle: string; affichage: string }

export type Fiche = {
  id: number
  theme: string
  auteurs: string[]
  encadrants: string[]
  annee: number | null
  filiere: Filiere | null
  status: StatutFiche
  acces: TypeAcces
  embargo_until: string | null
  doublon_probable: boolean
  created_at: string
}

export type Compteurs = Record<StatutFiche | 'total', number>
export type ListeFiches = { items: Fiche[]; total: number; page: number; page_size: number; counts: Compteurs }
export type References = { filieres: Filiere[]; annees: number[] }

export type RequeteFiches = {
  statut?: string
  q?: string
  annee?: string
  filiere?: string
  acces?: string
  page?: number
  page_size?: number
}

export const MEMOIRES_CHANGES = 'mnemia:memoires-changed'

export const memoiresApi = {
  lister: (requete: RequeteFiches) => {
    const p = new URLSearchParams()
    Object.entries(requete).forEach(([k, v]) => v !== undefined && v !== '' && p.set(k, String(v)))
    return api<ListeFiches>(`/memoires?${p}`)
  },
  references: () => api<References>('/references'),
}
