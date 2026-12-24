"""Découpage sans fuite et scellement du jeu de test.

Ordre imposé : doublons détectés (doublons.json) puis découpage par groupe.
Le test scellé est tiré par groupes, stratifié sur label x type de PDF ; il
est archivé dans une archive tar déterministe dont l'empreinte SHA-256 est
publiée dans le dépôt. Ses fichiers sont ensuite retirés du corpus de travail
et les manifestes de travail ne contiennent plus que le développement.
"""

from __future__ import annotations

import io
import json
import shutil
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES, VERSION_CONTRAT
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from sous_axe_1_1_corpus.construire_corpus import NOM_CORPUS

NOM_ARCHIVE = "test_scelle_v1.tar"
FICHIER_EMPREINTE_PUBLIEE = RACINE_AXE1 / "sous_axe_1_1_corpus" / "scelle" / "test_scelle_v1.sha256"
journal = configurer_journal("decoupage")


def strates(documents: list[dict[str, Any]]) -> np.ndarray:
    return np.array([f"{d['label']}|{d['type_pdf']}" for d in documents])


def tirer_test(documents: list[dict[str, Any]], groupes: dict[str, str], proportion: float, graine: int) -> set[str]:
    """Un pli d'un StratifiedGroupKFold à round(1 / proportion) plis forme le test."""
    plis = max(2, round(1 / proportion))
    separateur = StratifiedGroupKFold(n_splits=plis, shuffle=True, random_state=graine)
    y = strates(documents)
    g = np.array([groupes[d["doc_id"]] for d in documents])
    _, indices_test = next(separateur.split(np.zeros(len(documents)), y, g))
    return {documents[i]["doc_id"] for i in indices_test}


def plis_developpement(documents: list[dict[str, Any]], groupes: dict[str, str], k: int, graine: int) -> dict[str, int]:
    separateur = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=graine)
    y = strates(documents)
    g = np.array([groupes[d["doc_id"]] for d in documents])
    plis: dict[str, int] = {}
    for numero, (_, indices) in enumerate(separateur.split(np.zeros(len(documents)), y, g)):
        for i in indices:
            plis[documents[i]["doc_id"]] = numero
    return plis


def verifier_absence_fuite(groupes: dict[str, str], cotes: dict[str, str]) -> None:
    """Lève une erreur si un groupe de doublons se trouve de part et d'autre d'un découpage."""
    par_groupe: dict[str, set[str]] = {}
    for doc_id, cote in cotes.items():
        par_groupe.setdefault(groupes[doc_id], set()).add(cote)
    fuites = [g for g, c in par_groupe.items() if len(c) > 1]
    if fuites:
        raise RuntimeError(f"groupes à cheval sur le découpage : {fuites[:5]}")


def _ajouter(archive: tarfile.TarFile, nom: str, contenu: bytes) -> None:
    info = tarfile.TarInfo(nom)
    info.size = len(contenu)
    info.mtime = 0
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    archive.addfile(info, io.BytesIO(contenu))


def sceller(config: Configuration, documents_test: list[dict[str, Any]], annotations_test: list[dict[str, Any]]) -> Path:
    """Écrit l'archive tar déterministe du test et renvoie son chemin."""
    dossier = config.chemin("scelle")
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / NOM_ARCHIVE
    racine = config.racine_donnees
    fichiers: list[str] = []
    for d in documents_test:
        fichiers.append(d["fichier"])
        fichiers.extend(p["image"] for p in d["pages"])
        fichiers.append(f"{config.brute['chemins']['transcriptions']}/{d['doc_id']}.json")
    manifeste = {"version_contrat": VERSION_CONTRAT, "corpus": NOM_CORPUS, "synthetique": True, "documents": documents_test}
    annotations = {
        "version_contrat": VERSION_CONTRAT,
        "classes": CLASSES_ZONES,
        "repere": "pixels de l'image de page rendue au dpi_rendu, origine en haut à gauche",
        "annotations": annotations_test,
    }
    with tarfile.open(chemin, "w", format=tarfile.PAX_FORMAT) as archive:
        _ajouter(archive, "manifest/documents.json", json.dumps(manifeste, ensure_ascii=False, indent=2).encode())
        _ajouter(archive, "manifest/annotations.json", json.dumps(annotations, ensure_ascii=False, indent=2).encode())
        for relatif in sorted(fichiers):
            _ajouter(archive, relatif, (racine / relatif).read_bytes())
    return chemin


def purger_caches(config: Configuration, ids_test: set[str]) -> dict[str, int]:
    """Retire du dossier de caches tout ce qui concerne le test : compléments de génération,
    signatures de doublons (texte des couvertures) et vérité des doublons injectés.
    Avant le 18/12, les signatures gardaient le texte des 82 couvertures du test (contrôle anti-fuite, J2 DASSI).
    Renvoie le nombre d'entrées retirées par fichier.
    """
    retirees: dict[str, int] = {}
    caches = config.chemin("caches")
    for chemin in [caches / "complements_generation.json", *sorted(caches.glob("signatures_*.json"))]:
        if chemin.is_file():
            contenu = lire_json(chemin)
            gardees = {k: v for k, v in contenu.items() if k not in ids_test}
            retirees[chemin.name] = len(contenu) - len(gardees)
            ecrire_json(chemin, gardees)
    verite = caches / "doublons_injectes_verite.json"
    if verite.is_file():
        lignes = lire_json(verite)
        gardees_v = [ligne for ligne in lignes if ligne["doc_id"] not in ids_test and ligne["source"] not in ids_test]
        retirees[verite.name] = len(lignes) - len(gardees_v)
        ecrire_json(verite, gardees_v)
    return retirees


def main() -> None:
    config = charger_configuration()
    parametres = config.section("decoupage")
    graine = config.section("projet")["graine_globale"]
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    annotations = lire_json(config.chemin("annotations"), schema="annotations")["annotations"]
    groupes = lire_json(config.chemin("doublons"))["groupes"]
    if len(groupes) != len(documents):
        raise RuntimeError("doublons.json ne couvre pas tout le manifeste : relancer la détection")

    ids_test = tirer_test(documents, groupes, parametres["proportion_test_scelle"], graine)
    cotes = {d["doc_id"]: ("test" if d["doc_id"] in ids_test else "dev") for d in documents}
    verifier_absence_fuite(groupes, cotes)
    documents_dev = [d for d in documents if d["doc_id"] not in ids_test]
    documents_test = [d for d in documents if d["doc_id"] in ids_test]
    for d in documents:
        d["groupe"] = groupes[d["doc_id"]]

    plis = plis_developpement(documents_dev, groupes, parametres["plis_validation_croisee"], graine)
    verifier_absence_fuite(groupes, {i: str(p) for i, p in plis.items()})
    coupure = parametres["annee_coupure_temporelle"]
    decoupage = {
        "graine": graine,
        "regle": "StratifiedGroupKFold sur label x type_pdf, groupes = doublons",
        "developpement": sorted(plis),
        "plis": plis,
        "validation_pli": 0,
        "entrainement": sorted(i for i, p in plis.items() if p != 0),
        "validation": sorted(i for i, p in plis.items() if p == 0),
        "temporel": {
            "annee_coupure": coupure,
            "entrainement": sorted(d["doc_id"] for d in documents_dev if d["annee"] < coupure),
            "validation": sorted(d["doc_id"] for d in documents_dev if d["annee"] >= coupure),
        },
    }
    annotations_test = [a for a in annotations if a["doc_id"] in ids_test]
    archive = sceller(config, documents_test, annotations_test)
    empreinte = sha256_fichier(archive)
    FICHIER_EMPREINTE_PUBLIEE.parent.mkdir(parents=True, exist_ok=True)
    FICHIER_EMPREINTE_PUBLIEE.write_text(f"{empreinte}  {NOM_ARCHIVE}\n", encoding="utf-8")
    shutil.copyfile(FICHIER_EMPREINTE_PUBLIEE, config.chemin("scelle") / "SHA256SUMS")

    # Retrait physique des fichiers du test du corpus de travail.
    racine = config.racine_donnees
    for d in documents_test:
        (racine / d["fichier"]).unlink()
        for p in d["pages"]:
            (racine / p["image"]).unlink()
        (config.chemin("transcriptions") / f"{d['doc_id']}.json").unlink()
        (config.chemin("caches") / "numerique" / f"{d['doc_id']}.pdf").unlink(missing_ok=True)
    purger_caches(config, ids_test)
    ecrire_json(
        config.chemin("manifeste"),
        {"version_contrat": VERSION_CONTRAT, "corpus": NOM_CORPUS, "synthetique": True, "documents": documents_dev},
        schema="documents",
    )
    ecrire_json(
        config.chemin("annotations"),
        {
            "version_contrat": VERSION_CONTRAT,
            "classes": CLASSES_ZONES,
            "repere": "pixels de l'image de page rendue au dpi_rendu, origine en haut à gauche",
            "annotations": [a for a in annotations if a["doc_id"] not in ids_test],
        },
        schema="annotations",
    )
    ecrire_json(config.chemin("decoupages") / "decoupage.json", decoupage)

    def compter(docs: list[dict[str, Any]]) -> dict[str, int]:
        return dict(sorted(Counter(f"{d['label']}|{d['type_pdf']}" for d in docs).items()))

    bilan = {
        "documents_total": len(documents),
        "groupes_total": len(set(groupes.values())),
        "test_scelle": {"documents": len(documents_test), "strates": compter(documents_test)},
        "developpement": {"documents": len(documents_dev), "strates": compter(documents_dev)},
        "plis": {str(k): compter([d for d in documents_dev if plis[d["doc_id"]] == k]) for k in sorted(set(plis.values()))},
        "temporel": {k: len(decoupage["temporel"][k]) for k in ("entrainement", "validation")},
        "sha256_archive_test": empreinte,
        "taille_archive_octets": archive.stat().st_size,
    }
    ecrire_json(RACINE_AXE1 / "resultats" / "1_1_corpus" / "bilan_decoupage.json", bilan)
    journal.info("test scellé : %d documents, SHA-256 %s", len(documents_test), empreinte)


if __name__ == "__main__":
    main()
