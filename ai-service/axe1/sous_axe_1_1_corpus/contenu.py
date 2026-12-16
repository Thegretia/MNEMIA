"""Génération du contenu textuel synthétique : noms fictifs, thèmes, résumés et pages de corps.

Les noms sont fabriqués par assemblage de syllabes et ne proviennent d'aucune
liste de personnes réelles. L'établissement est fictif et nommé comme tel.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

ETABLISSEMENT = "Université de Démonstration MNEMIA"
FACULTE = "Faculté des Sciences synthétiques"

SYLLABES_NOM = [
    "mba",
    "ko",
    "ndo",
    "lé",
    "tsa",
    "gue",
    "fo",
    "ka",
    "mé",
    "nou",
    "bi",
    "dja",
    "té",
    "lo",
    "ngu",
    "ma",
    "zé",
    "kou",
    "wa",
    "pé",
    "ri",
    "so",
    "yé",
    "bo",
]
SYLLABES_PRENOM = [
    "a",
    "na",
    "li",
    "ro",
    "sé",
    "ma",
    "do",
    "ri",
    "lu",
    "ce",
    "té",
    "va",
    "mi",
    "bé",
    "ra",
    "no",
    "el",
    "an",
    "is",
    "or",
]
TITRES_ENCADRANT = ["Pr", "Dr", "Pr.", "Dr.", "Professeur", "Docteur"]
GRADES = ["Maître de Conférences", "Professeur", "Chargé de Cours", "Assistant"]

DOMAINES = {
    "Informatique": {
        "objets": [
            "des images satellitaires",
            "des réseaux de capteurs",
            "des documents numérisés",
            "des flux de données massives",
            "des réseaux sociaux",
            "des systèmes distribués",
            "des graphes de connaissances",
            "des séries temporelles",
        ],
        "methodes": [
            "apprentissage profond",
            "réseaux de neurones convolutifs",
            "méthodes à noyaux",
            "algorithmes génétiques",
            "apprentissage par renforcement",
            "forêts aléatoires",
            "modèles de Markov cachés",
            "techniques de compression",
        ],
        "applications": [
            "la détection d'anomalies",
            "la recommandation de contenus",
            "la classification automatique",
            "la sécurité des communications",
            "la planification de ressources",
            "l'aide au diagnostic",
        ],
    },
    "Mathématiques": {
        "objets": [
            "des équations aux dérivées partielles",
            "des processus stochastiques",
            "des matrices creuses",
            "des systèmes dynamiques",
            "des espaces de Sobolev",
            "des chaînes de Markov",
        ],
        "methodes": [
            "méthodes des éléments finis",
            "estimateurs bayésiens",
            "schémas aux différences finies",
            "méthodes variationnelles",
            "techniques de régularisation",
            "méthodes de Monte-Carlo",
        ],
        "applications": [
            "la modélisation épidémiologique",
            "l'optimisation de portefeuilles",
            "la dynamique des populations",
            "le traitement du signal",
            "la prévision hydrologique",
            "la mécanique des fluides",
        ],
    },
    "Physique": {
        "objets": [
            "des couches minces semi-conductrices",
            "des plasmas froids",
            "des matériaux pérovskites",
            "des nanostructures de carbone",
            "des ondes acoustiques",
            "des cellules photovoltaïques",
        ],
        "methodes": [
            "simulations ab initio",
            "spectroscopie Raman",
            "méthodes de dynamique moléculaire",
            "diffraction des rayons X",
            "modèles de transport",
            "calculs de structure électronique",
        ],
        "applications": [
            "la conversion d'énergie",
            "le stockage de l'hydrogène",
            "l'imagerie médicale",
            "la détection de gaz",
            "l'isolation thermique",
            "les capteurs optiques",
        ],
    },
    "Chimie": {
        "objets": [
            "des extraits végétaux",
            "des complexes de coordination",
            "des argiles naturelles",
            "des polymères biodégradables",
            "des eaux usées industrielles",
            "des huiles essentielles",
        ],
        "methodes": [
            "chromatographie liquide",
            "synthèse sol-gel",
            "électrochimie analytique",
            "spectrométrie de masse",
            "adsorption sur charbon actif",
            "catalyse hétérogène",
        ],
        "applications": [
            "la dépollution des eaux",
            "la conservation des aliments",
            "la valorisation des déchets",
            "la formulation de médicaments",
            "la protection contre la corrosion",
            "l'agriculture durable",
        ],
    },
    "Biologie": {
        "objets": [
            "des populations de moustiques",
            "des sols forestiers",
            "des souches bactériennes",
            "des plantes médicinales",
            "des écosystèmes aquatiques",
            "des cultures de manioc",
        ],
        "methodes": [
            "marqueurs moléculaires",
            "inventaires floristiques",
            "tests de sensibilité",
            "analyses phylogénétiques",
            "suivis écologiques",
            "cultures in vitro",
        ],
        "applications": [
            "la lutte antivectorielle",
            "la conservation de la biodiversité",
            "la sécurité alimentaire",
            "la santé publique",
            "l'amélioration variétale",
            "la gestion des ressources halieutiques",
        ],
    },
}

GABARITS_THEME = [
    "Étude {objet} par {methode} pour {application}",
    "Contribution à {application} : analyse {objet} par {methode}",
    "Analyse {objet} par {methode}",
    "Approche par {methode} pour {application}",
    "Modélisation {objet} par {methode} en vue de {application}",
]

PHRASES_CORPS = [
    "Ce travail s'intéresse à {application} dans un contexte où les ressources sont limitées.",
    "Nous proposons une démarche fondée sur {methode} appliquée à l'étude {objet}.",
    "Les expériences ont été conduites sur un jeu de données construit pour cette étude.",
    "Les résultats obtenus montrent une amélioration par rapport à l'approche de référence.",
    "Une analyse des limites de la méthode est présentée et des pistes sont discutées.",
    "Le premier chapitre présente l'état de l'art relatif à {application}.",
    "Le deuxième chapitre décrit la méthodologie retenue et les outils utilisés.",
    "Le troisième chapitre expose les résultats et leur interprétation.",
    "La validation repose sur des mesures répétées et sur une comparaison avec la littérature.",
    "Les paramètres du modèle ont été choisis à partir d'une étude de sensibilité.",
    "Cette approche ouvre des perspectives pour {application} à plus grande échelle.",
    "Les données utilisées proviennent de campagnes de mesures décrites en annexe.",
]

PHRASES_AUTRE = [
    "Ce document présente les activités menées au cours de la période considérée.",
    "Les tâches confiées ont porté sur {application} au sein de la structure d'accueil.",
    "Le cours aborde les notions fondamentales puis les applications pratiques.",
    "Chaque chapitre se termine par une série d'exercices corrigés.",
    "Les travaux pratiques permettent de mettre en œuvre {methode}.",
    "Nous remercions l'ensemble du personnel pour son accueil.",
    "Les objectifs pédagogiques sont rappelés en début de séance.",
    "La structure d'accueil intervient dans le domaine de {application}.",
]


@dataclass
class ContenuDocument:
    """Contenu sémantique d'un document, indépendant de sa mise en page."""

    label: str
    sous_type: str
    domaine: str
    theme: str
    auteurs: list[str]
    encadrants: list[str]
    titres_encadrants: list[str]
    annee: int
    resume: str
    a_resume: bool
    paragraphes_corps: list[str] = field(default_factory=list)
    mention_type: str = ""


def _mot(generateur: random.Random, syllabes: list[str], minimum: int, maximum: int) -> str:
    n = generateur.randint(minimum, maximum)
    return "".join(generateur.choice(syllabes) for _ in range(n))


def nom_fictif(generateur: random.Random) -> str:
    """NOM en capitales suivi d'un prénom, tous deux fabriqués."""
    nom = _mot(generateur, SYLLABES_NOM, 2, 3).upper()
    prenom = _mot(generateur, SYLLABES_PRENOM, 2, 3).capitalize()
    return f"{nom} {prenom}"


def _remplir(gabarit: str, vocabulaire: dict[str, list[str]], generateur: random.Random) -> str:
    return gabarit.format(
        objet=generateur.choice(vocabulaire["objets"]),
        methode=generateur.choice(vocabulaire["methodes"]),
        application=generateur.choice(vocabulaire["applications"]),
    )


def _theme(domaine: str, generateur: random.Random) -> str:
    texte = _remplir(generateur.choice(GABARITS_THEME), DOMAINES[domaine], generateur)
    return texte[0].upper() + texte[1:]


def _paragraphe(phrases: list[str], domaine: str, generateur: random.Random, n: int) -> str:
    choix = generateur.sample(phrases, k=min(n, len(phrases)))
    return " ".join(_remplir(p, DOMAINES[domaine], generateur) for p in choix)


SOUS_TYPES_AUTRE = ["rapport_stage", "polycopie", "article", "projet_tutore"]


def generer_contenu(label: str, generateur: random.Random, annees: tuple[int, int], proportion_resume: float) -> ContenuDocument:
    domaine = generateur.choice(list(DOMAINES))
    annee = generateur.randint(*annees)
    if label == "memoire":
        sous_type = "memoire_master"
        auteurs = [nom_fictif(generateur) for _ in range(generateur.choice([1, 1, 1, 2]))]
        encadrants = [nom_fictif(generateur) for _ in range(generateur.choice([1, 2, 2]))]
        mention = generateur.choice(
            [
                f"Mémoire présenté en vue de l'obtention du diplôme de Master en {domaine}",
                f"Mémoire de Master en {domaine}",
                f"Mémoire de fin d'études, Master {domaine}",
                f"Travail présenté en vue de l'obtention du Master en {domaine}",
            ]
        )
        phrases = PHRASES_CORPS
    else:
        sous_type = generateur.choice(SOUS_TYPES_AUTRE)
        auteurs = [nom_fictif(generateur) for _ in range(generateur.choice([1, 1, 2, 3]))]
        encadrants = [nom_fictif(generateur)] if sous_type in {"rapport_stage", "projet_tutore"} else []
        mention = {
            "rapport_stage": f"Rapport de stage, Master {domaine}",
            "polycopie": f"Support de cours, Licence {domaine}",
            "article": f"Article soumis, revue de {domaine}",
            "projet_tutore": f"Projet tutoré, Licence 3 {domaine}",
        }[sous_type]
        phrases = PHRASES_AUTRE + PHRASES_CORPS[:4]
    a_resume = generateur.random() < proportion_resume
    resume = _paragraphe(phrases, domaine, generateur, generateur.randint(4, 6)) if a_resume else ""
    corps = [_paragraphe(phrases, domaine, generateur, generateur.randint(5, 8)) for _ in range(6)]
    return ContenuDocument(
        label=label,
        sous_type=sous_type,
        domaine=domaine,
        theme=_theme(domaine, generateur),
        auteurs=auteurs,
        encadrants=encadrants,
        titres_encadrants=[generateur.choice(TITRES_ENCADRANT) for _ in encadrants],
        annee=annee,
        resume=resume,
        a_resume=a_resume,
        paragraphes_corps=corps,
        mention_type=mention,
    )
