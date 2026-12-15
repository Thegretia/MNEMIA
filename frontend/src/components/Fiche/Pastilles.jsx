import { AlertTriangle, Archive, CheckCircle2, Clock, EyeOff, Lock, Minus, Pencil, Sparkles } from 'lucide-react'
import { formaterDate } from './regles.js'
import s from './Fiche.module.css'

const T = 14

export function StatutMemoire({ statut }) {
  switch (statut) {
    case 'a_verifier':
      return <span className={`${s.pastille} ${s.pastilleAccent}`}><Clock size={T} aria-hidden />À vérifier</span>
    case 'publie':
      return <span className={`${s.pastille} ${s.pastilleSauge}`}><CheckCircle2 size={T} aria-hidden />Publié</span>
    case 'depublie':
      return <span className={`${s.pastille} ${s.pastilleNeutre}`}><EyeOff size={T} aria-hidden />Dépublié</span>
    case 'archive':
      return <span className={`${s.pastille} ${s.pastilleNeutre}`}><Archive size={T} aria-hidden />Archivé</span>
    default:
      return null
  }
}

export function AccesMemoire({ acces, jusquau }) {
  if (acces === 'confidentiel') {
    return <span className={`${s.pastille} ${s.pastilleConfidentiel}`}><Lock size={T} aria-hidden />Confidentiel</span>
  }
  if (acces === 'embargo') {
    return (
      <span className={`${s.pastille} ${s.pastilleEmbargo}`}>
        <Clock size={T} aria-hidden />
        Sous embargo{jusquau ? ` jusqu'au ${formaterDate(jusquau)}` : ''}
      </span>
    )
  }
  return null
}

export function Traitement({ traitement }) {
  if (traitement === 'non_reconnu') {
    return <span className={`${s.pastille} ${s.pastilleDanger}`}><AlertTriangle size={T} aria-hidden />Non reconnu</span>
  }
  return <span className={`${s.pastille} ${s.pastilleSauge}`}><CheckCircle2 size={T} aria-hidden />Traitement terminé</span>
}

/** État d'un champ proposé par la lecture automatique. */
export const ETATS = {
  detecte: { libelle: 'Détecté', icone: Sparkles, classe: s.pastilleNeutre },
  incertain: { libelle: 'Incertain', icone: AlertTriangle, classe: s.pastilleAccent },
  vide: { libelle: 'Vide', icone: Minus, classe: s.pastilleNeutre },
  corrige: { libelle: 'Corrigé', icone: Pencil, classe: s.pastilleContour },
}

export function EtatChamp({ etat }) {
  const e = ETATS[etat]
  if (!e) return null
  const Icone = e.icone
  return (
    <span className={`${s.pastille} ${e.classe}`}>
      <Icone size={T} aria-hidden />
      {e.libelle}
    </span>
  )
}
