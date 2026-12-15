// Règles communes à la revue (tâche 15) et à la modification (tâche 16).
// Le serveur refait les mêmes contrôles : ceux-ci servent au retour immédiat.

export const TAILLE_MAX_PDF = 50 * 1024 * 1024

export const OPTIONS_ACCES = [
  { valeur: 'normal', libelle: 'Accès normal', aide: 'Lisible par tous les utilisateurs connectés.' },
  {
    valeur: 'confidentiel',
    libelle: 'Confidentiel',
    aide: 'Lecture et assistant réservés aux personnes autorisées.',
  },
  { valeur: 'embargo', libelle: 'Sous embargo', aide: 'Ni lisible ni interrogeable avant la date choisie.' },
]

export function aujourdhui() {
  const d = new Date()
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function anneeMax() {
  return new Date().getFullYear() + 1
}

/**
 * Renvoie { champ: message } pour chaque champ invalide.
 * publication : contrôles complets (publier ou enregistrer une fiche publiée).
 * seulementAcces : ne contrôle que l'accès et la date d'embargo.
 */
export function erreursFiche(fiche, { publication = false, seulementAcces = false } = {}) {
  const e = {}

  if (!seulementAcces && publication) {
    if (!fiche.theme?.trim()) e.theme = 'Saisissez le thème du mémoire.'
    else if (fiche.theme.trim().length > 300) e.theme = 'Le thème ne doit pas dépasser 300 caractères.'
    if (!fiche.auteurs?.length) e.auteurs = 'Ajoutez au moins un auteur.'
    if (!fiche.encadrants?.length) e.encadrants = 'Ajoutez au moins un encadrant.'
    if (!fiche.filiere) e.filiere = 'Choisissez une filière.'
  }
  const anneeVide = fiche.annee === null || fiche.annee === undefined || fiche.annee === ''
  if (!seulementAcces && (publication || !anneeVide)) {
    const a = Number(fiche.annee)
    if (anneeVide || !Number.isInteger(a)) e.annee = 'Saisissez une année.'
    else if (a < 1980 || a > anneeMax()) e.annee = `L'année doit être comprise entre 1980 et ${anneeMax()}.`
  }

  if (fiche.acces === 'embargo') {
    if (!fiche.embargo_until) e.embargo_until = "Choisissez la date de fin d'embargo."
    else if (fiche.embargo_until <= aujourdhui()) e.embargo_until = "La date de fin d'embargo doit être dans le futur."
  }
  return e
}

export function controlerPdf(fichier) {
  if (!fichier) return 'Choisissez un fichier.'
  const estPdf = fichier.type === 'application/pdf' || fichier.name.toLowerCase().endsWith('.pdf')
  if (!estPdf) return 'Le fichier doit être un PDF.'
  if (fichier.size === 0) return 'Le fichier est vide.'
  if (fichier.size > TAILLE_MAX_PDF) return 'Le fichier dépasse 50 Mo.'
  return null
}

export function formaterTaille(octets) {
  if (octets < 1024 * 1024) return `${Math.max(1, Math.round(octets / 1024))} Ko`
  return `${(octets / (1024 * 1024)).toFixed(1).replace('.', ',')} Mo`
}

export function formaterDate(iso) {
  if (!iso) return ''
  const [a, m, j] = iso.split('-')
  return `${j}/${m}/${a}`
}

/** Compare deux valeurs de champ (texte, nombre ou liste de noms). */
export function memeValeur(a, b) {
  if (Array.isArray(a) || Array.isArray(b)) {
    const x = a ?? []
    const y = b ?? []
    return x.length === y.length && x.every((v, i) => v === y[i])
  }
  return (a ?? '') === (b ?? '') || String(a ?? '') === String(b ?? '')
}

/** Valeurs du formulaire à partir des données de l'API. */
export function versFormulaire(m) {
  return {
    theme: m.theme ?? '',
    auteurs: m.auteurs ?? [],
    encadrants: m.encadrants ?? [],
    annee: m.annee == null ? '' : String(m.annee),
    filiere: (typeof m.filiere === 'object' ? m.filiere?.code : m.filiere) ?? '',
    resume: m.resume ?? '',
  }
}

/** Données envoyées à l'API à partir du formulaire. */
export function versApi(v) {
  return {
    theme: v.theme.trim(),
    auteurs: v.auteurs,
    encadrants: v.encadrants,
    annee: v.annee === '' ? null : Number(v.annee),
    filiere: v.filiere || null,
    resume: v.resume.trim(),
  }
}
