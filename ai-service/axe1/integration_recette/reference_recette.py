"""Référence figée de la recette et contrôle avant ouverture du test scellé (tâches J4 et J5 de DASSI).

Deux commandes, qui n'ouvrent jamais l'archive scellée :

``preparer``
    Écrit ``resultats/recette/reference_recette.json`` à partir des seuls
    fichiers versionnés : empreinte publiée du test, composition attendue
    (effectifs du bilan de découpage), seuils des objectifs, version et
    empreintes des poids, empreintes des fichiers de mesure de validation. Le
    fichier est déterministe : le relancer sur les mêmes sources donne le même
    contenu.

``controler``
    Dresse la liste des conditions d'ouverture et indique pour chacune si elle
    est remplie : référence inchangée, empreinte de l'archive, journal
    d'ouverture absent, version active du registre promue par une personne
    nommée, poids conformes, contrôle anti-fuite valide, date atteinte. Le
    verdict ne remplace pas l'autorisation du responsable technique : il dit
    seulement si la commande d'ouverture sera acceptée.

Usage, depuis ``ai-service/axe1`` :
    python -m integration_recette.reference_recette preparer
    python -m integration_recette.reference_recette controler --version v1.0.0
Code de sortie de ``controler`` : 0 si le verdict est PRET, 1 sinon.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier
from integration_recette.boucle_controlee.registre import lire as lire_registre
from integration_recette.version_publiee import RACINE_PUBLIEE, fichiers_de_poids, lire_manifeste, versions_disponibles
from sous_axe_1_1_corpus.controles.verifier_anti_fuite import verifier_tout

FUSEAU = ZoneInfo("Africa/Douala")
RESULTATS = RACINE_AXE1 / "resultats"
FICHIER_REFERENCE = RESULTATS / "recette" / "reference_recette.json"
FICHIER_POIDS = RESULTATS / "poids_v0.5.0.sha256"
EMPREINTE_PUBLIEE = RACINE_AXE1 / "sous_axe_1_1_corpus" / "scelle" / "test_scelle_v1.sha256"
BILAN_DECOUPAGE = RESULTATS / "1_1_corpus" / "bilan_decoupage.json"
NOM_ARCHIVE = "test_scelle_v1.tar"
PREUVES_VALIDATION = [
    "recette/mesure_o5_validation.json",
    "recette/mesure_o5_validation_v1.0.0.json",
    "1_2_classification/rapport_classification.json",
    "1_2_classification/fusion_calibree.json",
    "1_3_detection/comparaison_detecteurs.json",
    "1_4_extraction/bout_en_bout_validation.json",
]
SORTIES_ATTENDUES = ["predictions.json", "extraction.json", "catalogue.csv", "temps.json"]

OK, KO, ATTENTE, AVERTISSEMENT = "ok", "ko", "attente", "avertissement"


@dataclass(frozen=True)
class Controle:
    nom: str
    statut: str
    detail: str


def lire_somme(chemin: Path) -> str:
    """Première empreinte d'un fichier au format ``sha256sum``."""
    return chemin.read_text(encoding="utf-8").split()[0]


def lire_poids(chemin: Path) -> dict[str, str]:
    """Empreintes des poids : chemin relatif (par rapport au dossier des modèles) vers SHA-256."""
    poids: dict[str, str] = {}
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if ligne.strip():
            empreinte, relatif = ligne.split(maxsplit=1)
            poids[relatif.strip()] = empreinte
    return poids


def poids_attendus(version: str) -> dict[str, str]:
    """Empreintes des poids : manifeste de la version publiée, ou liste figée de v0.5.0 quand il n'existe pas."""
    if version in versions_disponibles():
        return dict(sorted(fichiers_de_poids(lire_manifeste(version)["composants"]).items()))
    return lire_poids(FICHIER_POIDS)


def construire_reference(config: Configuration, version: str) -> dict[str, Any]:
    """Assemble la référence depuis les fichiers versionnés ; refuse une preuve de validation absente."""
    absentes = [p for p in PREUVES_VALIDATION if not (RESULTATS / p).is_file()]
    if absentes:
        raise FileNotFoundError(f"preuves de validation absentes : {absentes}")
    bilan = lire_json(BILAN_DECOUPAGE)
    decoupage = config.section("decoupage")
    classification = config.section("classification")
    detection = config.section("detection")
    extraction = config.section("extraction")
    return {
        "version_evaluee": version,
        "test_scelle": {
            "archive": NOM_ARCHIVE,
            "sha256_publie": lire_somme(EMPREINTE_PUBLIEE),
            "date_ouverture_minimale": decoupage["date_ouverture_test"],
            "documents": bilan["test_scelle"]["documents"],
            "strates": bilan["test_scelle"]["strates"],
        },
        "seuils_recette": {
            "O1_rappel_memoire_min": classification["rappel_objectif"],
            "O2_map50_min": detection["map_cible"],
            "O3_champs_exacts_min": extraction["exactitude_cible"],
            "O5_secondes_par_page_max": extraction["temps_cible_s_par_page"],
        },
        "poids": poids_attendus(version),
        "preuves_validation_sha256": {p: sha256_fichier(RESULTATS / p) for p in PREUVES_VALIDATION},
        "sorties_attendues": SORTIES_ATTENDUES,
    }


def controle_reference(reference: dict[str, Any], courante: dict[str, Any]) -> Controle:
    ecarts = sorted(cle for cle in courante if courante[cle] != reference.get(cle))
    if ecarts:
        return Controle("référence figée", KO, f"fichiers versionnés modifiés depuis la préparation : {', '.join(ecarts)}")
    return Controle("référence figée", OK, "les fichiers de mesure et l'empreinte publiée sont ceux de la préparation")


def controle_archive(config: Configuration, reference: dict[str, Any]) -> Controle:
    archive = config.chemin("scelle") / NOM_ARCHIVE
    if not archive.is_file():
        return Controle("archive scellée", KO, f"{NOM_ARCHIVE} absente du dossier de données")
    if sha256_fichier(archive) != reference["test_scelle"]["sha256_publie"]:
        return Controle("archive scellée", KO, "empreinte différente de l'empreinte publiée : seule l'archive d'origine est évaluable")
    return Controle("archive scellée", OK, "empreinte égale à l'empreinte publiée")


def controle_journal_ouverture(config: Configuration) -> Controle:
    if (config.chemin("scelle") / "journal_ouverture.json").exists():
        return Controle("journal d'ouverture", KO, "le test a déjà été ouvert : une seule évaluation est permise")
    return Controle("journal d'ouverture", OK, "aucune ouverture antérieure")


def controle_registre(registre: dict[str, Any], version: str) -> Controle:
    if registre.get("actif") != version:
        return Controle(
            "promotion de la version", KO, f"{version} n'est pas la version active du registre (actif : {registre.get('actif')})"
        )
    promotions = [h for h in registre.get("historique", []) if h.get("action") == "promotion" and h.get("version") == version]
    if not promotions or not str(promotions[-1].get("valide_par", "")).strip():
        return Controle("promotion de la version", KO, "aucune promotion nominative enregistrée pour cette version")
    derniere = promotions[-1]
    return Controle("promotion de la version", OK, f"promue par {derniere['valide_par']} le {derniere['date']}")


def controle_poids(dossier_modeles: Path, reference: dict[str, Any]) -> Controle:
    divergents: list[str] = []
    absents: list[str] = []
    for relatif, attendu in sorted(reference["poids"].items()):
        chemin = dossier_modeles / relatif
        if not chemin.is_file():
            chemin = RACINE_PUBLIEE / relatif
        if not chemin.is_file():
            absents.append(relatif)
        elif sha256_fichier(chemin) != attendu:
            divergents.append(relatif)
    if divergents:
        return Controle("poids de la version", KO, f"empreinte différente : {', '.join(divergents)}")
    if absents:
        return Controle(
            "poids de la version", AVERTISSEMENT, f"{len(absents)} fichier(s) absent(s) du dossier des modèles : {', '.join(absents)}"
        )
    return Controle("poids de la version", OK, f"{len(reference['poids'])} fichier(s) conformes")


def controle_date(aujourd_hui: date, reference: dict[str, Any]) -> Controle:
    ouverture = date.fromisoformat(reference["test_scelle"]["date_ouverture_minimale"])
    if aujourd_hui < ouverture:
        return Controle("date d'ouverture", ATTENTE, f"ouverture interdite avant le {ouverture.isoformat()}")
    return Controle("date d'ouverture", OK, f"date atteinte ({ouverture.isoformat()})")


def controle_anti_fuite(config: Configuration) -> Controle:
    try:
        rapport = verifier_tout(config)
    except (FileNotFoundError, KeyError) as erreur:
        return Controle("contrôle anti-fuite", KO, f"contrôle impossible, données absentes ou incomplètes : {erreur}")
    if rapport.erreurs:
        return Controle("contrôle anti-fuite", KO, f"{len(rapport.erreurs)} erreur(s) : {rapport.erreurs[0]}")
    return Controle("contrôle anti-fuite", OK, "verdict VALIDE")


def verdict(controles: list[Controle]) -> str:
    if any(c.statut == KO for c in controles):
        return "NON PRET"
    if any(c.statut == ATTENTE for c in controles):
        return "EN ATTENTE"
    return "PRET"


def controler(
    config: Configuration, version: str, aujourd_hui: date, verificateur_fuite: Callable[[Configuration], Controle] = controle_anti_fuite
) -> list[Controle]:
    reference = lire_json(FICHIER_REFERENCE)
    courante = construire_reference(config, version)
    controles = [
        controle_reference(reference, {c: courante[c] for c in ("test_scelle", "seuils_recette", "poids", "preuves_validation_sha256")}),
        controle_archive(config, reference),
        controle_journal_ouverture(config),
        controle_registre(lire_registre(config.chemin_boucle("registre")), version),
        controle_poids(config.chemin("modeles"), reference),
        verificateur_fuite(config),
        controle_date(aujourd_hui, reference),
    ]
    return controles


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = analyseur.add_subparsers(dest="commande", required=True)
    preparer = sous.add_parser("preparer", help="écrire la référence figée de la recette")
    preparer.add_argument("--version", default="v1.0.0")
    controle = sous.add_parser("controler", help="contrôler les conditions d'ouverture sans ouvrir l'archive")
    controle.add_argument("--version", required=True)
    controle.add_argument("--sortie", type=Path, help="rapport JSON")
    arguments = analyseur.parse_args(argv)
    config = charger_configuration()
    if arguments.commande == "preparer":
        ecrire_json(FICHIER_REFERENCE, construire_reference(config, arguments.version))
        print(f"Référence écrite : {FICHIER_REFERENCE.relative_to(RACINE_AXE1)}")
        return 0
    maintenant = datetime.now(FUSEAU)
    controles = controler(config, arguments.version, maintenant.date())
    resultat = verdict(controles)
    for c in controles:
        print(f"  {c.statut:<13} {c.nom} : {c.detail}")
    print(f"Verdict : {resultat}")
    if arguments.sortie:
        ecrire_json(
            arguments.sortie,
            {
                "date": maintenant.isoformat(timespec="seconds"),
                "version": arguments.version,
                "verdict": resultat,
                "controles": [c.__dict__ for c in controles],
            },
        )
    return 0 if resultat == "PRET" else 1


if __name__ == "__main__":
    sys.exit(main())
