"""Contrôle et gel du référentiel des labels et transcriptions (sous-axe 1.1, tâches J3 à J5 de TSAGUE Nydhelle).

Le référentiel est la vérité terrain saisie à la main sur les couvertures : un CSV privé, une ligne par document
(modèle : ``sous_axe_1_1_corpus/annotation/modeles/referentiel_modele.csv``). Il contient des noms de personnes et
ne quitte jamais le dossier privé ; seul le résumé écrit par ``figer`` est publiable.

    python -m donnees_reelles.controle_referentiel controler --csv referentiel.csv
          [--labels <labels YOLO>] [--manifeste manifeste_prive.csv] [--exclus identifiants.txt]
    python -m donnees_reelles.controle_referentiel figer --csv referentiel.csv --version v1 --prive <dossier privé>
    python -m donnees_reelles.controle_referentiel exporter --csv referentiel.csv --prive <dossier privé>

``exporter`` écrit ``annotation_a_remplir.csv``, la feuille que lit ``donnees_reelles.evaluation`` : le référentiel
devient ainsi la vérité de la mesure O1 et O3 sur les vrais mémoires. Code de sortie : 0 sans erreur, 1 sinon.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1
from commun.corpus import MOTIF_DOC_ID, plage_de

ZONES = ["theme", "auteurs", "encadrants", "annee"]  # classes YOLO, ordre figé
COLONNES = [
    "document_id",
    "source_kind",
    "document_type",
    *(c for zone in ZONES for c in (f"{zone}_brut", zone)),
    "zones_presentes",
    "statut_verification",
    "ambiguite",
    "verifie_par",
    "date_verification",
]
SOURCES = {"real", "synthetic"}
TYPES = {"memoire", "autre"}
STATUTS = {"a_verifier", "valide", "ambigu", "rejete"}
RE_ANNEE = re.compile(r"^\d{4}(-\d{4})?$")
RE_LIBELLE = re.compile(r"^\s*(th[eè]me|sujet|ann[ée]e)\b", re.IGNORECASE)
COLONNES_ANNOTATION = ["doc_id", "partie", "fichier", "est_memoire", "theme", "auteurs", "encadrants", "annee", "commentaire"]
Ligne = dict[str, str]


def lire_csv(chemin: Path) -> list[Ligne]:
    """CSV séparé par des virgules ou des points-virgules (Excel) ; cellules absentes ramenées à la chaîne vide."""
    lignes = chemin.read_text(encoding="utf-8-sig").splitlines()
    if not lignes:
        return []
    separateur = ";" if lignes[0].count(";") > lignes[0].count(",") else ","
    return [{k: (v or "").strip() for k, v in r.items() if k is not None} for r in csv.DictReader(lignes, delimiter=separateur)]


def personnes(valeur: str) -> list[str]:
    return [p.strip() for p in valeur.split("|") if p.strip()]


def zones_yolo(dossier: Path, doc_id: str) -> set[str] | None:
    for nom in (doc_id, f"{doc_id}_p1"):
        fichier = dossier / f"{nom}.txt"
        if fichier.exists():
            return {ZONES[int(ligne.split()[0])] for ligne in fichier.read_text(encoding="utf-8").splitlines() if ligne.strip()}
    return None


def controler_ligne(r: Ligne, exclus: set[str], labels: Path | None, connus: set[str] | None) -> tuple[list[str], list[str]]:
    """Erreurs et avertissements d'une ligne ; aucun message ne cite une valeur de champ."""
    erreurs: list[str] = []
    avertissements: list[str] = []
    doc_id, statut = r["document_id"], r["statut_verification"]
    if not MOTIF_DOC_ID.match(doc_id):
        erreurs.append("identifiant hors nomenclature (MNM- suivi de 6 chiffres)")
    elif r["source_kind"] == "real" and plage_de(doc_id) != "reel":
        erreurs.append("document réel hors de la plage MNM-400001 à MNM-499999 (registre privé)")
    if doc_id in exclus:
        erreurs.append("document exclu (lot scellé)")
    if connus is not None and doc_id not in connus:
        erreurs.append("absent du manifeste")
    for colonne, admis in (("source_kind", SOURCES), ("document_type", TYPES), ("statut_verification", STATUTS)):
        if r[colonne] not in admis:
            erreurs.append(f"{colonne} doit être {sorted(admis)}")
    zones = {z.strip() for z in re.split(r"[|;,]", r["zones_presentes"]) if z.strip()}
    if zones - set(ZONES):
        erreurs.append(f"zones inconnues {sorted(zones - set(ZONES))}")
    if r["document_type"] == "autre" and zones:
        erreurs.append("un document « autre » n'a pas de zones")
    for zone in ZONES:
        brut, norme = r[f"{zone}_brut"], r[zone]
        if zone in zones and statut == "valide" and not (brut and norme):
            erreurs.append(f"zone {zone} présente mais valeur brute ou normalisée vide")
        if zone not in zones and (brut or norme):
            erreurs.append(f"zone {zone} absente mais valeur renseignée")
        if zone in ("theme", "annee") and RE_LIBELLE.match(norme):
            avertissements.append(f"{zone} normalisé semble contenir le libellé")
    if r["annee"] and not RE_ANNEE.match(r["annee"]):
        erreurs.append("annee normalisée doit être AAAA ou AAAA-AAAA")
    elif r["annee"] and r["annee_brut"] and r["annee"][:4] not in r["annee_brut"]:
        erreurs.append("annee_brut ne contient pas l'année normalisée")
    if statut == "ambigu" and not r["ambiguite"]:
        erreurs.append("statut ambigu sans description")
    if statut == "valide" and not r["verifie_par"]:
        erreurs.append("statut valide sans verifie_par")
    if labels is not None and statut == "valide":
        attendu = zones_yolo(labels, doc_id)
        if attendu is None:
            avertissements.append("pas de label YOLO trouvé")
        elif attendu != zones:
            erreurs.append(f"zones {sorted(zones)} différentes du label YOLO {sorted(attendu)}")
    return erreurs, avertissements


def controler(
    lignes: list[Ligne], exclus: set[str] | None = None, labels: Path | None = None, connus: set[str] | None = None
) -> tuple[list[str], list[str], dict[str, Any]]:
    if not lignes:
        return ["CSV vide"], [], {}
    manquantes = [c for c in COLONNES if c not in lignes[0]]
    if manquantes:
        return [f"colonnes manquantes : {manquantes}"], [], {}
    erreurs: list[str] = []
    avertissements: list[str] = []
    vus: set[str] = set()
    for numero, r in enumerate(lignes, 2):  # la ligne 1 est l'en-tête
        etiquette = f"ligne {numero} ({r['document_id'] or '?'})"
        if r["document_id"] in vus:
            erreurs.append(f"{etiquette} : document_id en double")
        vus.add(r["document_id"])
        e, a = controler_ligne(r, exclus or set(), labels, connus)
        erreurs += [f"{etiquette} : {m}" for m in e]
        avertissements += [f"{etiquette} : {m}" for m in a]
    stats: dict[str, Any] = {"documents": len(lignes)}
    for colonne in ("document_type", "source_kind", "statut_verification"):
        stats[colonne] = dict(Counter(r[colonne] for r in lignes))
    if set(stats["document_type"]) != TYPES:
        avertissements.append("une seule classe présente (mémoire ou autre) : le rappel seul sera mesurable")
    return erreurs, avertissements, stats


def figer(source: Path, version: str, prive: Path, stats: dict[str, Any], n_avertissements: int) -> Path:
    """Copie datée du référentiel dans le dossier privé, son empreinte, et un résumé publiable sans nom."""
    cible = prive / f"referentiel_{version}.csv"
    if cible.exists():
        raise FileExistsError(f"{cible.name} existe déjà : choisir une autre version")
    prive.mkdir(parents=True, exist_ok=True)
    contenu = source.read_bytes()
    cible.write_bytes(contenu)
    empreinte = hashlib.sha256(contenu).hexdigest()
    (prive / f"referentiel_{version}.sha256").write_text(f"{empreinte}  {cible.name}\n", encoding="utf-8")
    resume = prive / f"referentiel_{version}_resume.md"
    resume.write_text(
        f"# Référentiel {version} (résumé sans noms)\n\n- Documents : {stats['documents']}\n- Types : {stats['document_type']}\n"
        f"- Provenance : {stats['source_kind']}\n- Statuts : {stats['statut_verification']}\n- SHA-256 du CSV : {empreinte}\n"
        f"- Avertissements au gel : {n_avertissements}\n",
        encoding="utf-8",
    )
    return resume


def exporter_annotation(lignes: list[Ligne], prive: Path) -> int:
    """Feuille ``annotation_a_remplir.csv`` lue par ``donnees_reelles.evaluation`` : lignes validées, partie du manifeste."""
    manifeste = {r["doc_id"]: r for r in lire_csv(prive / "manifeste_prive.csv") if r["representant"] == "oui"}
    cible = prive / "annotation_a_remplir.csv"
    retenues = [r for r in lignes if r["statut_verification"] == "valide" and r["document_id"] in manifeste]
    with cible.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES_ANNOTATION)
        ecrivain.writeheader()
        for r in retenues:
            ecrivain.writerow(
                {
                    "doc_id": r["document_id"],
                    "partie": manifeste[r["document_id"]]["partie"],
                    "fichier": manifeste[r["document_id"]]["fichier"],
                    "est_memoire": "oui" if r["document_type"] == "memoire" else "non",
                    "theme": r["theme"],
                    "auteurs": " ; ".join(personnes(r["auteurs"])),
                    "encadrants": " ; ".join(personnes(r["encadrants"])),
                    "annee": r["annee"],
                    "commentaire": r["ambiguite"],
                }
            )
    return len(retenues)


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("commande", choices=["controler", "figer", "exporter"])
    analyseur.add_argument("--csv", type=Path, required=True)
    analyseur.add_argument("--labels", type=Path, help="dossier des labels YOLO, comparés aux zones déclarées")
    analyseur.add_argument("--manifeste", type=Path, help="manifeste_prive.csv de donnees_reelles.inventaire")
    analyseur.add_argument("--exclus", type=Path, help="identifiants interdits, un par ligne (lot scellé)")
    analyseur.add_argument("--version", help="version du gel, par exemple v1")
    analyseur.add_argument("--prive", type=Path, help="dossier privé de sortie")
    a = analyseur.parse_args(argv)
    if a.commande != "controler" and (a.prive is None or RACINE_AXE1.parents[1] in a.prive.resolve().parents):
        analyseur.error("--prive est obligatoire et doit être hors du dépôt")
    if a.commande == "figer" and not a.version:
        analyseur.error("--version est obligatoire pour figer")
    lignes = lire_csv(a.csv)
    exclus = set(a.exclus.read_text(encoding="utf-8").split()) if a.exclus else None
    connus = {r["doc_id"] for r in lire_csv(a.manifeste)} if a.manifeste else None
    erreurs, avertissements, stats = controler(lignes, exclus, a.labels, connus)
    for titre, messages in (("ERREUR", erreurs), ("avertissement", avertissements)):
        for message in messages:
            print(f"{titre} : {message}")
    print(f"{len(erreurs)} erreur(s), {len(avertissements)} avertissement(s). Résumé : {stats}")
    if erreurs:
        return 1
    if a.commande == "figer":
        print(f"Gelé. Seul {figer(a.csv, a.version, a.prive, stats, len(avertissements)).name} est publiable.")
    elif a.commande == "exporter":
        print(f"{exporter_annotation(lignes, a.prive)} ligne(s) écrites dans annotation_a_remplir.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
