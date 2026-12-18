"""Correspondance entre les quatre zones détectées et les champs de métadonnées
(Axe 1, sous-axe 1.3, J3).

Règle du plan : tout champ absent ou inconnu reste VIDE, sans invention.

DÉPENDANCES (voir README_correspondance_zones_champs.md) :
  - Noms exacts des quatre classes : TCHAKOENG (protocole de classes, J1/J3).
  - YAML du dataset de détection : KPOUMIE (J3), pour le contrôle des noms.
  - Guide d'annotation THEME/AUTEURS/ENCADRANTS/ANNEE : KONO TCHOUMBA.
  - Le nom du champ « resume » : pas de zone, il vient de l'extraction native.
"""

import json
import sys

# zone (nom de classe YOLO) -> champ du catalogue
ZONE_VERS_CHAMP = {
    "THEME": {"champ": "theme", "type": "texte"},
    "AUTEURS": {"champ": "auteurs", "type": "liste_de_textes"},
    "ENCADRANTS": {"champ": "encadrants", "type": "liste_de_textes"},
    "ANNEE": {"champ": "annee", "type": "entier"},
}

# Champs qui n'ont PAS de zone : alimentés par l'extraction native.
CHAMPS_SANS_ZONE = {
    "resume": "copié exactement depuis la section « Résumé » du PDF natif, sinon vide",
}

# Valeur « vide » de chaque type (jamais de valeur inventée).
_VIDE = {"texte": "", "liste_de_textes": [], "entier": None}


def _normaliser_zone(nom):
    return str(nom).strip().upper()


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
    # Usage : python correspondance_zones_champs.py dataset.yaml
    if len(sys.argv) != 2:
        sys.exit("Usage : python correspondance_zones_champs.py dataset.yaml")
    print(json.dumps(verifier_noms_classes(lire_noms_yaml(sys.argv[1])), ensure_ascii=False, indent=2))
