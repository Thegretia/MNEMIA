// Simulation de l'API de revue et de modification, utilisée tant que le
// backend n'est pas disponible. Les données vivent en mémoire : elles sont
// réinitialisées au rechargement de la page.
//
// Mémoires de démonstration :
//   /revue/1               fiche à vérifier, doublon probable, encadrant incertain
//   /revue/2               lecture automatique échouée : saisie manuelle
//   /revue/nouveau         saisie manuelle complète avec dépôt du PDF
//   /memoires/3/modifier   publié, sous embargo
//   /memoires/4/modifier   archivé
//   /memoires/5/modifier   dépublié, confidentiel
//
// Pour tester la restauration (administrateur seulement), taper dans la
// console : localStorage.setItem('mnemia.mock.role', 'admin')
import { erreursFiche } from '../components/Fiche/regles.js'

const LATENCE = 450

const FILIERES = [
  { code: 'GL', libelle: 'Génie Logiciel', affichage: 'Génie Logiciel' },
  { code: 'SDIA', libelle: 'Science des données et IA', affichage: 'SDIA' },
  { code: 'RT', libelle: 'Réseaux et Télécommunications', affichage: 'Réseaux et Télécoms' },
  { code: 'SI', libelle: "Systèmes d'information", affichage: "Systèmes d'information" },
]
const ANNEES = [2026, 2025, 2024, 2023, 2022]

function filiere(code) {
  return FILIERES.find((f) => f.code === code) ?? null
}

/* ---------- Page de garde factice (SVG) ---------- */

function echapper(texte) {
  return String(texte).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c])
}

function couper(texte, max) {
  const lignes = []
  let ligne = ''
  for (const mot of texte.split(' ')) {
    if ((ligne + ' ' + mot).trim().length > max) {
      lignes.push(ligne)
      ligne = mot
    } else ligne = (ligne + ' ' + mot).trim()
  }
  if (ligne) lignes.push(ligne)
  return lignes
}

function pageDeGarde({ theme, auteur, encadrant, annee, floue = false }) {
  const lignesTheme = couper(theme, 40)
  const t = (y, texte, taille, graisse = 400) =>
    `<text x="300" y="${y}" font-size="${taille}" font-weight="${graisse}" text-anchor="middle">${echapper(texte)}</text>`
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 800" width="600" height="800">
  <defs><filter id="f"><feGaussianBlur stdDeviation="${floue ? 2.6 : 0}"/></filter></defs>
  <rect width="600" height="800" fill="#fff"/>
  <g font-family="Georgia, 'Times New Roman', serif" fill="#1d1d1d" filter="url(#f)">
    ${t(56, 'UNIVERSITÉ DE DOUALA', 15, 700)}
    ${t(78, 'ÉCOLE NATIONALE SUPÉRIEURE POLYTECHNIQUE', 13, 700)}
    ${t(122, 'Département Informatique et Télécommunications', 11)}
    <line x1="200" y1="160" x2="400" y2="160" stroke="#9aa5a2"/>
    ${t(214, 'MÉMOIRE DE MASTER', 12)}
    ${lignesTheme.map((l, i) => t(262 + i * 26, l, 19, 700)).join('')}
    ${t(390, 'Présenté par', 12)}
    ${t(412, auteur, 13, 700)}
    ${t(468, 'Sous la direction de', 12)}
    ${t(490, encadrant, 13, 700)}
    ${t(612, `Année académique ${annee}`, 12)}
  </g>
</svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

// Zones lues sur la page de garde : [x, y, largeur, hauteur], en fraction de la page.
const ZONES = {
  theme: [0.06, 0.295, 0.88, 0.11],
  auteurs: [0.32, 0.465, 0.36, 0.065],
  encadrants: [0.29, 0.563, 0.42, 0.065],
  annee: [0.26, 0.742, 0.48, 0.042],
}

/* ---------- Données ---------- */

function memoire(d) {
  return {
    resume: '',
    acces: 'normal',
    embargo_until: null,
    pdf: { nom: `memoire_${d.id}.pdf`, pages: 70, taille_octets: 2_400_000 },
    corriges: [],
    ...d,
  }
}

const base = [
  memoire({
    id: 1,
    status: 'a_verifier',
    traitement: 'termine',
    confiance: 0.78,
    doublon_id: 6,
    theme: 'Classification automatique des pages de garde par réseaux convolutifs légers',
    auteurs: ['Ngo Bassa Line'],
    encadrants: ['Pr. Mbarga Etiene'],
    annee: 2026,
    filiere: null,
    corriges: ['annee'],
    detection: {
      theme: { etat: 'detecte' },
      auteurs: { etat: 'detecte' },
      encadrants: { etat: 'incertain', message: "Lecture incertaine : vérifiez l'orthographe du nom." },
      annee: { etat: 'detecte' },
      filiere: { etat: 'vide' },
      resume: { etat: 'vide', message: 'Aucune section « Résumé » trouvée dans le PDF : le champ reste vide.' },
    },
    couverture: {
      theme: 'Classification automatique des pages de garde par réseaux convolutifs légers',
      auteur: 'NGO BASSA Line',
      encadrant: 'Pr. MBARGA Étienne',
      annee: '2025-2026',
    },
    pdf: { nom: 'memoire_ngo_bassa_2026.pdf', pages: 74, taille_octets: 3_100_000 },
  }),
  memoire({
    id: 2,
    status: 'a_verifier',
    traitement: 'non_reconnu',
    confiance: null,
    doublon_id: null,
    theme: '',
    auteurs: [],
    encadrants: [],
    annee: null,
    filiere: null,
    detection: {},
    couverture: {
      theme: "Optimisation de la chaîne logistique d'une PME par apprentissage par renforcement",
      auteur: 'FOTSO Brice',
      encadrant: 'Dr. EYEBE Marie',
      annee: '2024-2025',
      floue: true,
    },
    pdf: { nom: 'scan_0042.pdf', pages: 58, taille_octets: 9_800_000 },
  }),
  memoire({
    id: 3,
    status: 'publie',
    theme: 'Plateforme de télémédecine pour les centres de santé ruraux',
    auteurs: ['Abena Christelle'],
    encadrants: ['Dr. Nkoulou Samuel'],
    annee: 2025,
    filiere: 'GL',
    resume:
      'Conception d’une application web légère permettant des consultations à distance avec une connexion intermittente.',
    acces: 'embargo',
    embargo_until: '2027-06-30',
    pdf: { nom: 'memoire_abena_2025.pdf', pages: 62, taille_octets: 2_700_000 },
  }),
  memoire({
    id: 4,
    status: 'archive',
    theme: 'Détection de fraudes dans le mobile money par forêts aléatoires',
    auteurs: ['Tchakounte Paul', 'Mbida Rose'],
    encadrants: ['Pr. Owona Jean'],
    annee: 2022,
    filiere: 'SDIA',
    resume: 'Étude comparative de modèles supervisés sur des transactions anonymisées.',
  }),
  memoire({
    id: 5,
    status: 'depublie',
    theme: "Sécurisation d'un réseau de campus par segmentation et supervision",
    auteurs: ['Essomba Kevin'],
    encadrants: ['Dr. Ngono Alice', 'M. Biya Roland'],
    annee: 2024,
    filiere: 'RT',
    acces: 'confidentiel',
  }),
  memoire({
    id: 6,
    status: 'publie',
    theme: 'Classification des pages de garde par CNN',
    auteurs: ['Ngo Bassa Line'],
    encadrants: ['Pr. Mbarga Étienne'],
    annee: 2025,
    filiere: 'SDIA',
    resume: 'Première version du classifieur de pages de garde, entraînée sur 1 200 documents.',
  }),
]

const store = new Map(base.map((m) => [m.id, m]))
let prochainId = 100

/* ---------- Outils ---------- */

const pause = () => new Promise((r) => setTimeout(r, LATENCE))
const copie = (v) => structuredClone(v)
const estAdmin = () => {
  try {
    return localStorage.getItem('mnemia.mock.role') === 'admin'
  } catch {
    return false
  }
}

export function fichesMock(ErreurApi) {
  const introuvable = () =>
    new ErreurApi(404, { code: 'not_found', message: "Ce mémoire n'existe pas ou a été supprimé." })

  function trouver(id) {
    const m = store.get(Number(id))
    if (!m || m.status === 'refuse') throw introuvable()
    return m
  }

  function verifier(fiche) {
    const champs = erreursFiche(fiche, { publication: true })
    if (Object.keys(champs).length) {
      throw new ErreurApi(422, { code: 'invalid_fiche', message: 'Certains champs sont à compléter.', champs })
    }
  }

  function appliquer(m, fiche) {
    for (const cle of ['theme', 'auteurs', 'encadrants', 'annee', 'filiere', 'resume', 'acces', 'embargo_until']) {
      if (cle in fiche) m[cle] = fiche[cle]
    }
    if (fiche.corriges) m.corriges = fiche.corriges
    if (m.acces !== 'embargo') m.embargo_until = null
  }

  function enRevue(m) {
    const champ = (cle) => {
      const d = m.detection[cle] ?? { etat: 'vide' }
      return {
        valeur: m[cle],
        etat: m.corriges.includes(cle) ? 'corrige' : d.etat,
        etat_detection: d.etat,
        message: d.message ?? null,
        zone: m.traitement === 'termine' ? (ZONES[cle] ?? null) : null,
      }
    }
    const doublon = m.doublon_id ? store.get(m.doublon_id) : null
    return {
      id: m.id,
      status: m.status,
      traitement: m.traitement,
      confiance: m.confiance,
      page_garde: m.couverture ? { url: pageDeGarde(m.couverture) } : null,
      doublon: doublon && {
        id: doublon.id,
        theme: doublon.theme,
        auteurs: doublon.auteurs,
        encadrants: doublon.encadrants,
        annee: doublon.annee,
        filiere: filiere(doublon.filiere),
        resume: doublon.resume,
      },
      champs: Object.fromEntries(
        ['theme', 'auteurs', 'encadrants', 'annee', 'filiere', 'resume'].map((c) => [c, champ(c)]),
      ),
      acces: m.acces,
      embargo_until: m.embargo_until,
    }
  }

  function enDetail(m) {
    return {
      id: m.id,
      theme: m.theme,
      auteurs: m.auteurs,
      encadrants: m.encadrants,
      annee: m.annee,
      filiere: filiere(m.filiere),
      resume: m.resume,
      status: m.status,
      acces: m.acces,
      embargo_until: m.embargo_until,
      pdf: m.pdf,
      permissions: { peut_restaurer: estAdmin() },
    }
  }

  return {
    async references() {
      await pause()
      return { filieres: copie(FILIERES), annees: [...ANNEES] }
    },

    async lireRevue(id) {
      await pause()
      return copie(enRevue(trouver(id)))
    },

    async enregistrerBrouillon(id, fiche) {
      await pause()
      const m = trouver(id)
      appliquer(m, fiche)
      return copie(enRevue(m))
    },

    async publier(id, fiche, { confirmerDoublon = false } = {}) {
      await pause()
      const m = trouver(id)
      if (m.status !== 'a_verifier') {
        throw new ErreurApi(409, { code: 'deja_traitee', message: 'Cette fiche a déjà été traitée.' })
      }
      verifier(fiche)
      if (m.doublon_id && !confirmerDoublon) {
        throw new ErreurApi(409, {
          code: 'doublon_probable',
          message: 'Un mémoire proche existe déjà. Confirmez après vérification.',
        })
      }
      appliquer(m, fiche)
      m.status = 'publie'
      return copie(enDetail(m))
    },

    async refuser(id) {
      await pause()
      const m = trouver(id)
      if (m.status !== 'a_verifier') {
        throw new ErreurApi(409, { code: 'deja_traitee', message: 'Cette fiche a déjà été traitée.' })
      }
      m.status = 'refuse'
    },

    async creerManuellement(fiche, pdf, { publier }) {
      await pause()
      if (!pdf) throw new ErreurApi(422, { code: 'pdf_requis', message: 'Joignez le PDF du mémoire.' })
      if (publier) verifier(fiche)
      const m = memoire({
        id: prochainId++,
        status: publier ? 'publie' : 'a_verifier',
        traitement: 'non_reconnu',
        confiance: null,
        doublon_id: null,
        detection: {},
        theme: '',
        auteurs: [],
        encadrants: [],
        annee: null,
        filiere: null,
        pdf: { nom: pdf.name, pages: 60, taille_octets: pdf.size },
      })
      appliquer(m, fiche)
      store.set(m.id, m)
      return copie(enDetail(m))
    },

    async lireMemoire(id) {
      await pause()
      return copie(enDetail(trouver(id)))
    },

    async modifierFiche(id, fiche) {
      await pause()
      const m = trouver(id)
      if (m.status === 'archive') {
        throw new ErreurApi(409, { code: 'archive', message: 'Restaurez le mémoire avant de le modifier.' })
      }
      verifier(fiche)
      appliquer(m, fiche)
      return copie(enDetail(m))
    },

    async remplacerPdf(id, pdf) {
      await pause()
      const m = trouver(id)
      m.pdf = { nom: pdf.name, pages: 40 + Math.round(Math.random() * 60), taille_octets: pdf.size }
      return copie(enDetail(m))
    },

    async modifierAcces(id, acces, embargoJusquau) {
      await pause()
      const m = trouver(id)
      const champs = erreursFiche({ acces, embargo_until: embargoJusquau }, { seulementAcces: true })
      if (Object.keys(champs).length) {
        throw new ErreurApi(422, { code: 'invalid_acces', message: champs.embargo_until, champs })
      }
      appliquer(m, { acces, embargo_until: embargoJusquau })
      return copie(enDetail(m))
    },

    async changerStatut(id, action) {
      await pause()
      const m = trouver(id)
      const transitions = {
        depublier: { de: ['publie'], vers: 'depublie' },
        republier: { de: ['depublie'], vers: 'publie' },
        archiver: { de: ['publie', 'depublie'], vers: 'archive' },
        restaurer: { de: ['archive'], vers: 'depublie' },
      }
      const t = transitions[action]
      if (action === 'restaurer' && !estAdmin()) {
        throw new ErreurApi(403, { code: 'forbidden', message: "Seul l'administrateur peut restaurer un mémoire." })
      }
      if (!t || !t.de.includes(m.status)) {
        throw new ErreurApi(409, { code: 'transition_invalide', message: "Cette action n'est plus possible. Rechargez la page." })
      }
      m.status = t.vers
      return copie(enDetail(m))
    },
  }
}
