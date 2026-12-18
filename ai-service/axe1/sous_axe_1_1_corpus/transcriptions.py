"""Transcriptions de référence synthétiques, reliées aux doc_id du corpus.

Chaque document du corpus synthétique reçoit le texte de ses pages (couverture, résumé,
corps) et ses champs de vérité. Le texte d'un document ne dépend que de son doc_id et de la
graine : régénérer donne exactement le même fichier.

    python -m sous_axe_1_1_corpus.transcriptions generer --documents documents.json --sortie transcriptions.json
    python -m sous_axe_1_1_corpus.transcriptions generer --doc-ids MNM-000001 MNM-000002 --sortie transcriptions.json
    python -m sous_axe_1_1_corpus.transcriptions verifier --transcriptions transcriptions.json [--documents documents.json]

Contrat : contrats/transcriptions.schema.json (commun/contrats.py, schéma « transcriptions »).
Aucun nom réel : auteurs et encadrants sont fabriqués par sous_axe_1_1_corpus.contenu.nom_fictif.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path
from typing import Any

from commun.config import charger_configuration
from commun.contrats import VERSION_CONTRAT, ErreurContrat, valider
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_texte
from sous_axe_1_1_corpus.contenu import ETABLISSEMENT, FACULTE, ContenuDocument, generer_contenu

NOM_GENERATEUR = "sous_axe_1_1_corpus.transcriptions"
SEPARATEUR_PAGES = "\n\f\n"


def graine_document(doc_id: str, graine: int) -> int:
    """Graine propre à un document : stable, indépendante de l'ordre de génération."""
    return int(sha256_texte(f"{graine}:{doc_id}")[:16], 16)


def texte_couverture(contenu: ContenuDocument) -> str:
    lignes = [ETABLISSEMENT, FACULTE, f"Département de {contenu.domaine}", "", contenu.mention_type, "", contenu.theme, ""]
    lignes += ["Présenté par :", *contenu.auteurs]
    if contenu.encadrants:
        lignes += ["", "Sous la direction de :"]
        lignes += [f"{titre} {nom}" for titre, nom in zip(contenu.titres_encadrants, contenu.encadrants, strict=True)]
    lignes += ["", f"Année académique {contenu.annee - 1}-{contenu.annee}"]
    return "\n".join(lignes)


def transcrire(doc_id: str, label: str, graine: int, annees: tuple[int, int], proportion_resume: float) -> dict[str, Any]:
    contenu = generer_contenu(label, random.Random(graine_document(doc_id, graine)), annees, proportion_resume)
    textes = [texte_couverture(contenu)]
    if contenu.a_resume:
        textes.append("Résumé\n\n" + contenu.resume)
    textes += contenu.paragraphes_corps
    return {
        "doc_id": doc_id,
        "label": label,
        "source": "synthetique",
        "langue": "fr",
        "champs": {
            "theme": contenu.theme,
            "auteurs": list(contenu.auteurs),
            "encadrants": list(contenu.encadrants),
            "annee": str(contenu.annee),
            "resume": contenu.resume,
        },
        "pages": [{"page": i, "texte": t} for i, t in enumerate(textes, start=1)],
        "sha256_texte": sha256_texte(SEPARATEUR_PAGES.join(textes)),
    }


def generer(documents: list[tuple[str, str]], corpus: str, graine: int) -> dict[str, Any]:
    reglages = charger_configuration().section("corpus")
    annees = (reglages["annees"][0], reglages["annees"][1])
    donnees = {
        "version_contrat": VERSION_CONTRAT,
        "corpus": corpus,
        "synthetique": True,
        "generateur": {"nom": NOM_GENERATEUR, "graine": graine},
        "transcriptions": [transcrire(d, label, graine, annees, reglages["proportion_resume"]) for d, label in sorted(documents)],
    }
    valider(donnees, "transcriptions")
    return donnees


def verifier(donnees: dict[str, Any], doc_ids_connus: set[str] | None = None) -> list[str]:
    """Schéma, unicité, liaison aux doc_id, empreinte du texte et présence des champs sur la couverture."""
    try:
        valider(donnees, "transcriptions")
    except ErreurContrat as erreur:
        return [str(erreur)]
    erreurs = []
    vus: set[str] = set()
    for t in donnees["transcriptions"]:
        doc_id = t["doc_id"]
        if doc_id in vus:
            erreurs.append(f"{doc_id} : transcription en double")
        vus.add(doc_id)
        if doc_ids_connus is not None and doc_id not in doc_ids_connus:
            erreurs.append(f"{doc_id} : doc_id absent du corpus")
        numeros = [p["page"] for p in t["pages"]]
        if numeros != list(range(1, len(numeros) + 1)):
            erreurs.append(f"{doc_id} : pages non numérotées de 1 à n")
        if sha256_texte(SEPARATEUR_PAGES.join(p["texte"] for p in t["pages"])) != t["sha256_texte"]:
            erreurs.append(f"{doc_id} : sha256_texte ne correspond pas au texte")
        couverture = t["pages"][0]["texte"]
        champs = t["champs"]
        attendus = [champs["theme"], champs["annee"], *champs["auteurs"], *champs["encadrants"]]
        erreurs += [f"{doc_id} : « {v} » absent de la couverture" for v in attendus if v and v not in couverture]
        if champs["resume"] and not any(champs["resume"] in p["texte"] for p in t["pages"]):
            erreurs.append(f"{doc_id} : résumé absent des pages")
    if doc_ids_connus is not None:
        erreurs += [f"{d} : document sans transcription" for d in sorted(doc_ids_connus - vus)]
    return erreurs


def documents_du_corpus(chemin: Path) -> tuple[list[tuple[str, str]], str]:
    corpus = lire_json(chemin, "documents")
    return [(d["doc_id"], d["label"]) for d in corpus["documents"]], corpus["corpus"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Transcriptions synthétiques reliées aux doc_id")
    sous = parser.add_subparsers(dest="commande", required=True)
    g = sous.add_parser("generer")
    source = g.add_mutually_exclusive_group(required=True)
    source.add_argument("--documents", type=Path, help="documents.json du corpus synthétique")
    source.add_argument("--doc-ids", nargs="+", help="doc_id MNM-NNNNNN (label memoire)")
    g.add_argument("--corpus", default="mnemia_synthetique")
    g.add_argument("--graine", type=int, default=20261216)
    g.add_argument("--sortie", type=Path, required=True)
    v = sous.add_parser("verifier")
    v.add_argument("--transcriptions", type=Path, required=True)
    v.add_argument("--documents", type=Path, help="documents.json pour contrôler la liaison aux doc_id")
    args = parser.parse_args()

    if args.commande == "generer":
        if args.documents:
            documents, corpus = documents_du_corpus(args.documents)
        else:
            documents, corpus = [(d, "memoire") for d in args.doc_ids], args.corpus
        donnees = generer(documents, corpus, args.graine)
        ecrire_json(args.sortie, donnees, "transcriptions")
        print("Transcriptions écrites :", len(donnees["transcriptions"]))
        return
    connus = {d for d, _ in documents_du_corpus(args.documents)[0]} if args.documents else None
    erreurs = verifier(lire_json(args.transcriptions), connus)
    print("Erreurs :", len(erreurs))
    for e in erreurs:
        print(" ", e)
    raise SystemExit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
