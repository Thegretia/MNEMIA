"""Correspondance entre les quatre zones détectées et les champs de métadonnées
(Axe 1, sous-axe 1.3, J3). Auteur : DONGTSAGUE AYMLE Miguel.

Règle du plan : tout champ absent ou inconnu reste VIDE, sans invention.

Sources : noms des classes dans commun/contrats.py (CLASSES_ZONES) et
sous_axe_1_3_detection/format_yolo/config/classes.yaml (alias « titre » de la chaîne
YOLO historique résolu par regles_boites.nom_canonique) ; types des champs dans le
contrat extraction.json, où toutes les valeurs sont des textes ou des listes de textes.
Le champ « resume » n'a pas de zone : il vient de l'extraction native.

Usage (depuis ai-service/axe1) :
    python -m sous_axe_1_3_detection.correspondance_zones_champs sous_axe_1_3_detection/yolo/data.yaml
"""

import json
import sys

from commun.contrats import CLASSES_ZONES
from sous_axe_1_3_detection.format_yolo.regles_boites import nom_canonique

# zone (nom de classe YOLO) -> champ du catalogue. L'année reste un texte : le contrat
# extraction.json n'accepte que des textes ou des listes de textes (valeur vide : "").
ZONE_VERS_CHAMP = {
    "THEME": {"champ": "theme", "type": "texte"},
    "AUTEURS": {"champ": "auteurs", "type": "liste_de_textes"},
    "ENCADRANTS": {"champ": "encadrants", "type": "liste_de_textes"},
    "ANNEE": {"champ": "annee", "type": "texte"},
}
assert list(ZONE_VERS_CHAMP) == CLASSES_ZONES, "ordre des zones différent du contrat"

# Champs qui n'ont PAS de zone : alimentés par l'extraction native.
CHAMPS_SANS_ZONE = {
    "resume": "copié exactement depuis la section « Résumé » du PDF natif, sinon vide",
}

# Valeur « vide » de chaque type (jamais de valeur inventée).
_VIDE = {"texte": "", "liste_de_textes": []}


def _normaliser_zone(nom):
    """Casse et espaces ignorés ; « titre » (chaîne YOLO historique) vaut THEME."""
    return nom_canonique(str(nom)).upper()


def champ_pour_zone(zone):
    """Nom du champ associé à une zone. ValueError si la zone est inconnue."""
    cle = _normaliser_zone(zone)
    if cle not in ZONE_VERS_CHAMP:
        raise ValueError(f"zone inconnue : {zone!r} (attendues : {sorted(ZONE_VERS_CHAMP)})")
    return ZONE_VERS_CHAMP[cle]["champ"]


def champs_vides():
    """Tous les champs du catalogue à leur valeur vide."""
    resultat = {info["champ"]: _VIDE[info["type"]] for info in ZONE_VERS_CHAMP.values()}
    for champ in CHAMPS_SANS_ZONE:
        resultat[champ] = ""
    # Copie des listes pour éviter de partager le même objet entre documents.
    return {k: (list(v) if isinstance(v, list) else v) for k, v in resultat.items()}


def appliquer_correspondance(textes_par_zone):
    """Place les textes bruts lus dans chaque zone dans les champs du catalogue.

    textes_par_zone : {"THEME": "...", "AUTEURS": ["..."], ...}
    Les zones non détectées restent vides. Aucune normalisation ici (rôle du J4).
    """
    champs = champs_vides()
    for zone, valeur in textes_par_zone.items():
        champs[champ_pour_zone(zone)] = valeur
    return champs


def verifier_noms_classes(noms_classes):
    """Compare les noms de classes du dataset YOLO aux zones attendues.

    Retourne {"manquantes": [...], "inconnues": [...], "ok": bool}.
    """
    presents = {_normaliser_zone(n) for n in noms_classes}
    attendues = set(ZONE_VERS_CHAMP)
    manquantes = sorted(attendues - presents)
    inconnues = sorted(presents - attendues)
    return {"manquantes": manquantes, "inconnues": inconnues, "ok": not manquantes and not inconnues}


def lire_noms_yaml(chemin):
    """Lit la clé « names » d'un YAML YOLO (liste ou dictionnaire id -> nom)."""
    import yaml  # PyYAML, déjà utilisé ailleurs dans l'Axe 1

    with open(chemin, encoding="utf-8") as flux:
        noms = yaml.safe_load(flux)["names"]
    return list(noms.values()) if isinstance(noms, dict) else list(noms)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage : python -m sous_axe_1_3_detection.correspondance_zones_champs dataset.yaml")
    print(json.dumps(verifier_noms_classes(lire_noms_yaml(sys.argv[1])), ensure_ascii=False, indent=2))
