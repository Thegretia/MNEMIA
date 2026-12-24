/** Textes de la page d'accueil, en français (par défaut) et en anglais. */

export type Langue = "fr" | "en";
export const LANGUES: Langue[] = ["fr", "en"];

const fr = {
  choixLangue: "Langue",
  slogan: ["Archiver", "Rechercher", "Explorer"],
  accroche: "Les mémoires de l'ENSPD, archivés, consultables et explorés grâce à l'intelligence artificielle.",
  seConnecter: "Se connecter",
  creerCompte: "Créer un compte",
  decouvrir: "Découvrir",
  installation: {
    bouton: "Installer l'application",
    aideAvant: "Touchez",
    aidePartager: "Partager",
    aideApres: ", puis « Sur l'écran d'accueil ».",
  },
  fonctionnement: {
    surtitre: "Fonctionnement",
    titre: "Comment ça marche",
    introduction: "De la soutenance à la recherche, en quatre étapes.",
    etape: "Étape",
    etapes: [
      { titre: "Dépôt du mémoire", texte: "Le personnel importe le mémoire au format PDF." },
      {
        titre: "Extraction par l'IA",
        texte: "Lecture du texte (OCR), détection des zones et classification CNN + RNN préparent la fiche.",
      },
      { titre: "Validation humaine", texte: "Un membre du personnel vérifie la fiche avant toute publication." },
      {
        titre: "Recherche et exploration",
        texte: "Catalogue filtré, recherche à partir de la photo d'une page et assistant qui cite ses sources.",
      },
    ],
    legendeVideo: "MNEMIA en vidéo",
    descriptionVideo: "Vidéo de présentation de MNEMIA",
  },
  contributeurs: {
    surtitre: "Promotion IV",
    titre: "Les contributeurs",
    formation: "Master 1 Science des Données et Intelligence Artificielle (SDIA)",
    encadrement: "Encadrement scientifique",
    // Intitulé fourni tel quel ; traduction française à décider.
    titreEncadrante: "Senior Lecturer and researcher in Artificial Intelligence",
    realisation: "Réalisation",
    etudiants: "Les étudiants de la Promotion IV",
    axes: "Données et IA, backend et infrastructure, frontend et intégration.",
    liste: "Liste des contributeurs",
    telecharger: "Télécharger la liste des contributeurs (PDF)",
  },
  pied: {
    signification: "Mémoires Numérisés, Explorés et Mis en valeur par l'Intelligence Artificielle",
    liens: "Liens du pied de page",
    contributeurs: "Contributeurs",
    mentions: "© 2026 MNEMIA · Projet CNN et RNN · Promotion IV SDIA · ENSPD",
  },
};

export type TextesAccueil = typeof fr;

const en: TextesAccueil = {
  choixLangue: "Language",
  slogan: ["Archive", "Search", "Explore"],
  accroche: "ENSPD theses, archived, searchable and explored with artificial intelligence.",
  seConnecter: "Log in",
  creerCompte: "Create an account",
  decouvrir: "Discover",
  installation: {
    bouton: "Install the app",
    aideAvant: "Tap",
    aidePartager: "Share",
    aideApres: ", then “Add to Home Screen”.",
  },
  fonctionnement: {
    surtitre: "Process",
    titre: "How it works",
    introduction: "From the thesis defense to search, in four steps.",
    etape: "Step",
    etapes: [
      { titre: "Thesis upload", texte: "Staff upload the thesis as a PDF." },
      {
        titre: "AI extraction",
        texte: "Text recognition (OCR), zone detection and CNN + RNN classification prepare the record.",
      },
      { titre: "Human review", texte: "A staff member checks the record before any publication." },
      {
        titre: "Search and exploration",
        texte: "Filtered catalogue, search from a photo of a page, and an assistant that cites its sources.",
      },
    ],
    legendeVideo: "MNEMIA in video",
    descriptionVideo: "MNEMIA presentation video",
  },
  contributeurs: {
    surtitre: "Promotion IV",
    titre: "Contributors",
    formation: "Master 1 Data Science and Artificial Intelligence (SDIA)",
    encadrement: "Scientific supervision",
    titreEncadrante: "Senior Lecturer and researcher in Artificial Intelligence",
    realisation: "Built by",
    etudiants: "The students of Promotion IV",
    axes: "Data and AI, backend and infrastructure, frontend and integration.",
    liste: "List of contributors",
    telecharger: "Download the list of contributors (PDF)",
  },
  pied: {
    signification: "Theses digitized, explored and showcased by Artificial Intelligence",
    liens: "Footer links",
    contributeurs: "Contributors",
    mentions: "© 2026 MNEMIA · CNN and RNN project · Promotion IV SDIA · ENSPD",
  },
};

export const textes: Record<Langue, TextesAccueil> = { fr, en };
