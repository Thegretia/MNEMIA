import { Archive, Check, Clock, EyeOff, FileX, Loader, Lock, XCircle } from 'lucide-react'
import type { StatutImport } from '../services/imports'
import type { StatutFiche, TypeAcces } from '../services/memoires'

const T = 15

export function StatutMemoire({ statut }: { statut: StatutFiche }) {
  switch (statut) {
    case 'a_verifier':
      return <span className="pastille pastille--inconnu"><Clock size={T} aria-hidden />À vérifier</span>
    case 'publie':
      return <span className="pastille pastille--ok"><Check size={T} aria-hidden />Publié</span>
    case 'depublie':
      return <span className="pastille pastille--inactif"><EyeOff size={T} aria-hidden />Dépublié</span>
    case 'archive':
      return <span className="pastille pastille--inactif"><Archive size={T} aria-hidden />Archivé</span>
    default:
      return null
  }
}

export function Acces({ acces }: { acces: TypeAcces }) {
  if (acces === 'confidentiel')
    return <span className="pastille pastille--confidentiel"><Lock size={T} aria-hidden />Confidentiel</span>
  if (acces === 'embargo')
    return <span className="pastille pastille--embargo"><Clock size={T} aria-hidden />Sous embargo</span>
  return <span className="pastille pastille--contour">Accès normal</span>
}

export function StatutFichier({ statut }: { statut: StatutImport }) {
  switch (statut) {
    case 'termine':
      return <span className="pastille pastille--ok"><Check size={T} aria-hidden />Terminé</span>
    case 'en_cours':
      return <span className="pastille pastille--cours"><Loader size={T} className="tourne" aria-hidden />En cours</span>
    case 'en_attente':
      return <span className="pastille pastille--attente"><Clock size={T} aria-hidden />En attente</span>
    case 'recu':
      return <span className="pastille pastille--attente"><Clock size={T} aria-hidden />Reçu</span>
    case 'non_reconnu':
      return <span className="pastille pastille--inconnu"><FileX size={T} aria-hidden />Non reconnu</span>
    case 'echoue':
      return <span className="pastille pastille--echec"><XCircle size={T} aria-hidden />Échoué</span>
    default:
      return null
  }
}
