"""Contrôle anti-fuite du découpage et du test scellé (tâche J2 de DASSI).

Vérifie, sans ouvrir l'archive scellée :

1. le découpage : entraînement et validation disjoints, qui couvrent exactement
   le développement ; plis et découpage temporel inclus dans le développement ;
2. les groupes de doublons : aucun groupe à cheval sur test/développement, sur
   deux plis, ou sur entraînement/validation ;
3. le corpus de travail : manifeste, annotations, transcriptions et noms de
   fichiers ne contiennent aucun document du test ;
4. les artefacts publiés (``resultats/``, ``modeles_publies/``) : aucun
   identifiant du test n'y apparaît ;
5. le scellé : empreinte de l'archive égale à celle écrite au scellement,
   comparée aussi à l'empreinte publiée, et journal d'ouverture absent.

Les identifiants du test sont déduits de ``doublons.json`` (tous les documents)
moins le développement : la liste du test n'est jamais lue dans l'archive.

Usage, depuis ``ai-service/axe1`` (variable MNEMIA_AXE1_DONNEES positionnée) :
    python -m sous_axe_1_1_corpus.controles.verifier_anti_fuite [--sortie rapport.json] [--purger-caches]
Code de sortie : 0 si aucune erreur, 1 sinon.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier

MOTIF_DOC_ID = re.compile(r"MNM-[0-9]{6}")
NOM_ARCHIVE = "test_scelle_v1.tar"
EMPREINTE_PUBLIEE = RACINE_AXE1 / "sous_axe_1_1_corpus" / "scelle" / "test_scelle_v1.sha256"
SUFFIXES_ARTEFACTS = {".json", ".csv", ".txt", ".yaml", ".md"}


@dataclass
class Rapport:
    erreurs: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    mesures: dict[str, Any] = field(default_factory=dict)

    @property
    def verdict(self) -> str:
        return "VALIDE" if not self.erreurs else "FUITE OU INCOHERENCE"


def _apercu(ids: Iterable[str], n: int = 5) -> str:
    liste = sorted(ids)
    return ", ".join(liste[:n]) + (f" (+{len(liste) - n})" if len(liste) > n else "")


def verifier_decoupage(decoupage: Mapping[str, Any], rapport: Rapport) -> None:
    dev = set(decoupage["developpement"])
    entr, val = set(decoupage["entrainement"]), set(decoupage["validation"])
    if entr & val:
        rapport.erreurs.append(f"entraînement et validation partagent {len(entr & val)} documents : {_apercu(entr & val)}")
    if entr | val != dev:
        rapport.erreurs.append(f"entraînement + validation ne couvrent pas le développement ({len(dev ^ (entr | val))} écarts)")
    if set(decoupage["plis"]) != dev:
        rapport.erreurs.append("les plis ne couvrent pas exactement le développement")
    pli_validation = decoupage.get("validation_pli", 0)
    if {i for i, p in decoupage["plis"].items() if p == pli_validation} != val:
        rapport.erreurs.append(f"la validation n'est pas le pli {pli_validation}")
    temporel = decoupage.get("temporel", {})
    t_entr, t_val = set(temporel.get("entrainement", [])), set(temporel.get("validation", []))
    if t_entr & t_val:
        rapport.erreurs.append("découpage temporel : entraînement et validation se recouvrent")
    if not (t_entr | t_val) <= dev:
        rapport.erreurs.append("découpage temporel : documents hors développement")
    rapport.mesures["developpement"] = len(dev)
    rapport.mesures["entrainement"] = len(entr)
    rapport.mesures["validation"] = len(val)


def verifier_groupes(groupes: Mapping[str, str], decoupage: Mapping[str, Any], ids_test: set[str], rapport: Rapport) -> None:
    dev = set(decoupage["developpement"])
    cotes: dict[str, dict[str, str]] = {
        "test/développement": {i: ("test" if i in ids_test else "dev") for i in dev | ids_test},
        "plis": {i: str(p) for i, p in decoupage["plis"].items()},
        "entraînement/validation": {i: ("validation" if i in set(decoupage["validation"]) else "entrainement") for i in dev},
    }
    for nom, cote in cotes.items():
        par_groupe: dict[str, set[str]] = defaultdict(set)
        for doc_id, valeur in cote.items():
            par_groupe[groupes.get(doc_id, doc_id)].add(valeur)
        a_cheval = sorted(g for g, valeurs in par_groupe.items() if len(valeurs) > 1)
        if a_cheval:
            rapport.erreurs.append(f"{len(a_cheval)} groupe(s) de doublons à cheval sur {nom} : {_apercu(a_cheval)}")
    temporel = decoupage.get("temporel", {})
    cote_temporelle = {i: "e" for i in temporel.get("entrainement", [])} | {i: "v" for i in temporel.get("validation", [])}
    par_groupe_t: dict[str, set[str]] = defaultdict(set)
    for doc_id, valeur in cote_temporelle.items():
        par_groupe_t[groupes.get(doc_id, doc_id)].add(valeur)
    a_cheval_t = [g for g, v in par_groupe_t.items() if len(v) > 1]
    if a_cheval_t:
        rapport.avertissements.append(f"{len(a_cheval_t)} groupe(s) à cheval sur la coupure temporelle (années différentes)")
    rapport.mesures["groupes"] = len(set(groupes.values()))
    rapport.mesures["documents_groupes"] = len(groupes)


def chercher_identifiants(nom: str, contenu: str, ids_test: set[str], rapport: Rapport) -> None:
    trouves = set(MOTIF_DOC_ID.findall(contenu)) & ids_test
    if trouves:
        rapport.erreurs.append(f"{nom} contient {len(trouves)} identifiant(s) du test : {_apercu(trouves)}")


def verifier_corpus_de_travail(config: Configuration, decoupage: Mapping[str, Any], ids_test: set[str], rapport: Rapport) -> None:
    dev = set(decoupage["developpement"])
    documents = lire_json(config.chemin("manifeste"))["documents"]
    ids_manifeste = {d["doc_id"] for d in documents}
    if ids_manifeste != dev:
        rapport.erreurs.append(f"documents.json diffère du développement ({len(ids_manifeste ^ dev)} écarts)")
    ids_annotations = {a["doc_id"] for a in lire_json(config.chemin("annotations"))["annotations"]}
    if ids_annotations & ids_test:
        rapport.erreurs.append(f"annotations.json contient des documents du test : {_apercu(ids_annotations & ids_test)}")
    racine = config.racine_donnees
    fichiers_test = []
    for chemin in racine.rglob("*"):
        if config.chemin("scelle") in chemin.parents or not chemin.is_file():
            continue
        if set(MOTIF_DOC_ID.findall(chemin.name)) & ids_test:
            fichiers_test.append(str(chemin.relative_to(racine)))
    if fichiers_test:
        rapport.erreurs.append(f"{len(fichiers_test)} fichier(s) du test présents hors du scellé : {_apercu(fichiers_test)}")
    for cache in sorted(config.chemin("caches").glob("*.json")):
        chercher_identifiants(f"caches/{cache.name}", cache.read_text(encoding="utf-8"), ids_test, rapport)
    rapport.mesures["documents_manifeste"] = len(ids_manifeste)


def verifier_artefacts_publies(dossiers: Iterable[Path], ids_test: set[str], rapport: Rapport) -> None:
    n = 0
    for dossier in dossiers:
        for chemin in sorted(dossier.rglob("*")):
            if chemin.is_file() and chemin.suffix in SUFFIXES_ARTEFACTS:
                n += 1
                nom = str(chemin.relative_to(RACINE_AXE1)) if RACINE_AXE1 in chemin.parents else str(chemin)
                chercher_identifiants(nom, chemin.read_text(encoding="utf-8", errors="replace"), ids_test, rapport)
    rapport.mesures["artefacts_publies_examines"] = n


def verifier_scelle(config: Configuration, rapport: Rapport) -> None:
    dossier = config.chemin("scelle")
    archive = dossier / NOM_ARCHIVE
    if not archive.is_file():
        rapport.erreurs.append("archive scellée absente")
        return
    empreinte = sha256_fichier(archive)
    locale = (dossier / "SHA256SUMS").read_text(encoding="utf-8").split()[0] if (dossier / "SHA256SUMS").is_file() else None
    publiee = EMPREINTE_PUBLIEE.read_text(encoding="utf-8").split()[0]
    if locale and empreinte != locale:
        rapport.erreurs.append("l'archive scellée a changé depuis le scellement (SHA256SUMS)")
    if empreinte != publiee:
        rapport.avertissements.append(
            "archive locale différente de l'empreinte publiée : corpus régénéré, ou archive d'origine gardée ailleurs "
            "(seule l'archive d'origine sert à la recette)"
        )
    if (dossier / "journal_ouverture.json").exists():
        rapport.avertissements.append("le test scellé a déjà été ouvert (journal_ouverture.json)")
    rapport.mesures["empreinte_archive"] = empreinte
    rapport.mesures["empreinte_publiee"] = publiee


def verifier_tout(config: Configuration) -> Rapport:
    rapport = Rapport()
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    groupes: dict[str, str] = lire_json(config.chemin("doublons"))["groupes"]
    ids_test = set(groupes) - set(decoupage["developpement"])
    rapport.mesures["test_deduit"] = len(ids_test)
    verifier_decoupage(decoupage, rapport)
    verifier_groupes(groupes, decoupage, ids_test, rapport)
    verifier_corpus_de_travail(config, decoupage, ids_test, rapport)
    verifier_artefacts_publies([RACINE_AXE1 / "resultats", RACINE_AXE1 / "modeles_publies"], ids_test, rapport)
    verifier_scelle(config, rapport)
    return rapport


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--sortie", type=Path, help="rapport JSON")
    analyseur.add_argument("--purger-caches", action="store_true", help="retirer d'abord du dossier de caches les entrées du test")
    arguments = analyseur.parse_args(argv)
    config = charger_configuration()
    if arguments.purger_caches:
        from sous_axe_1_1_corpus.decoupage import purger_caches

        groupes = lire_json(config.chemin("doublons"))["groupes"]
        ids_test = set(groupes) - set(lire_json(config.chemin("decoupages") / "decoupage.json")["developpement"])
        print(f"Caches purgés : {purger_caches(config, ids_test)}")
    rapport = verifier_tout(config)
    resume = {"verdict": rapport.verdict, "erreurs": rapport.erreurs, "avertissements": rapport.avertissements, "mesures": rapport.mesures}
    if arguments.sortie:
        ecrire_json(arguments.sortie, resume)
    print(f"Verdict : {rapport.verdict}")
    for ligne in rapport.erreurs:
        print(f"  ERREUR : {ligne}")
    for ligne in rapport.avertissements:
        print(f"  avertissement : {ligne}")
    print(f"  mesures : {rapport.mesures}")
    return 0 if not rapport.erreurs else 1


if __name__ == "__main__":
    sys.exit(main())
