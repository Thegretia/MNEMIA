"""Découpage sans fuite des vrais mémoires et scellement du lot de test.

Ordre : inventaire (manifest.csv) puis typologie (typologie.csv) puis ce script.

    python -m sous_axe_1_1_corpus.decoupage_reel decouper --entree <dossier> --manifeste manifest.csv \
        --typologie typologie.csv --sortie <dossier privé> [--validation 0.2] [--bilan scellement.json]
    python -m sous_axe_1_1_corpus.decoupage_reel verifier --sortie <dossier privé> --typologie typologie.csv

Règles (protocole des vrais mémoires, docs/protocole_donnees_reelles.md, §3) :
1. Un groupe réunit les copies exactes (même document_id), les quasi-copies relevées par la
   typologie et les pièces d'un même mémoire déposées à part (couverture « _i2 » ou « ,5 »
   à côté du corps « _i1 » ou du numéro de base, dans le même dossier). Des liens ajoutés à la
   main peuvent compléter ces règles (``--liens``, CSV document_id_a,document_id_b).
2. Les fichiers vides, corrompus, protégés ou à convertir sont exclus et listés avec leur motif.
3. Les groupes entiers sont tirés, stratifiés par type (numérique, scanné, mixte, image),
   vers « developpement » ou « scelle » (proportion et graine de configs/axe1.yaml,
   section donnees_reelles). Le nombre de groupes scellés est la proportion du total,
   répartie entre strates au plus fort reste. ``--validation`` découpe en plus le développement en
   « train » et « validation », toujours par groupes entiers.
4. Le lot scellé est copié dans une archive tar déterministe dont les membres portent
   l'identifiant anonyme, jamais le nom d'origine. Son SHA-256 et l'empreinte du lot
   (même formule que donnees_reelles.inventaire.empreinte_lot) sont écrits dans le bilan.
   L'archive n'est pas chiffrée : le scellement tient au stockage séparé et à l'accès restreint.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import tarfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

import numpy as np

from commun.config import charger_configuration
from commun.hachage import sha256_fichier, sha256_texte

NOM_ARCHIVE = "test_scelle_reel_v1.tar"
TYPES_RETENUS = {"numerique", "scanne", "mixte", "image"}
COLONNES_SPLITS = ["document_id", "chemin_relatif", "sha256", "type_document", "groupe", "partie", "motif_exclusion"]
# Suffixe d'une pièce déposée à part : ev_27_GRT_i1 / ev_27_GRT_i2, D_015 / D_015,5.
MOTIF_PIECE = re.compile(r"^(?P<base>.+?)(?:[_ -]i[12]|,\d+)$", re.IGNORECASE)


def empreinte_lot(sha_documents: list[str]) -> str:
    """Même formule que donnees_reelles.inventaire.empreinte_lot."""
    return sha256_texte("\n".join(sorted(sha_documents)) + "\n")


class Groupes:
    """Union-find sur les identifiants de documents."""

    def __init__(self, ids: list[str]) -> None:
        self.parent = {i: i for i in ids}

    def racine(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def unir(self, a: str, b: str) -> None:
        if a not in self.parent or b not in self.parent:
            return
        ra, rb = self.racine(a), self.racine(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def cle_rattachement(chemin_relatif: str) -> tuple[str, str]:
    """Clé (dossier, base du nom) : deux pièces d'un même mémoire déposées à part la partagent."""
    chemin = PurePosixPath(chemin_relatif)
    nom = chemin.stem.strip()
    trouve = MOTIF_PIECE.match(nom)
    base = trouve.group("base") if trouve else nom
    return str(chemin.parent), base.strip().lower()


def lire_csv(chemin: Path) -> list[dict[str, str]]:
    with open(chemin, newline="", encoding="utf-8-sig") as flux:
        return list(csv.DictReader(flux))


def motif_exclusion(entree: dict[str, str], type_document: str) -> str:
    if entree["etat_lecture"] != "ok":
        return entree["etat_lecture"]
    if type_document not in TYPES_RETENUS:
        return type_document or "non_analyse"
    return ""


def construire_groupes(
    manifeste: list[dict[str, str]], typologie: dict[str, dict[str, str]], liens_manuels: list[tuple[str, str]]
) -> tuple[dict[str, str], dict[str, str]]:
    """Retourne {document_id: groupe} pour les documents retenus et {document_id: motif} pour les exclus."""
    exclus: dict[str, str] = {}
    retenus: list[str] = []
    for entree in manifeste:
        doc_id = entree["document_id"]
        motif = motif_exclusion(entree, typologie.get(entree["chemin_relatif"], {}).get("type_document", ""))
        if motif:
            exclus.setdefault(doc_id, motif)
        elif doc_id not in retenus:
            retenus.append(doc_id)
    retenus = [d for d in retenus if d not in exclus]
    groupes = Groupes(sorted(retenus))

    for ligne in typologie.values():
        for voisin in filter(None, ligne.get("quasi_doublon_de", "").split(";")):
            groupes.unir(ligne["document_id"], voisin)
    pieces: dict[tuple[str, str], set[str]] = defaultdict(set)
    for entree in manifeste:
        if entree["document_id"] in groupes.parent:
            pieces[cle_rattachement(entree["chemin_relatif"])].add(entree["document_id"])
    for ensemble in pieces.values():
        premier, *autres = sorted(ensemble)
        for autre in autres:
            groupes.unir(premier, autre)
    for a, b in liens_manuels:
        groupes.unir(a, b)
    return {d: groupes.racine(d) for d in retenus}, exclus


def repartir(effectifs: dict[str, int], proportion: float) -> dict[str, int]:
    """Nombre de groupes tirés par strate : total arrondi à l'unité la plus proche, réparti
    au plus fort reste (une petite strate n'est pas condamnée à zéro par l'arrondi)."""
    total = math.floor(proportion * sum(effectifs.values()) + 0.5)
    ideal = {s: proportion * n for s, n in effectifs.items()}
    nombres = {s: math.floor(v) for s, v in ideal.items()}
    restes = sorted(effectifs, key=lambda s: (-(ideal[s] - nombres[s]), s))
    for s in restes[: max(0, total - sum(nombres.values()))]:
        nombres[s] += 1
    return nombres


def tirer(
    groupes_par_strate: dict[str, list[str]], proportion: float, generateur: np.random.Generator, nom_tire: str, nom_reste: str
) -> dict[str, str]:
    partie: dict[str, str] = {}
    nombres = repartir({s: len(g) for s, g in groupes_par_strate.items()}, proportion)
    for strate in sorted(groupes_par_strate):
        liste = sorted(groupes_par_strate[strate])
        ordre = generateur.permutation(len(liste))
        for rang, indice in enumerate(ordre):
            partie[liste[indice]] = nom_tire if rang < nombres[strate] else nom_reste
    return partie


def partager(groupes: dict[str, str], types: dict[str, str], proportion_scelle: float, validation: float, graine: int) -> dict[str, str]:
    """Tire des groupes entiers, stratifiés par type, et renvoie {document_id: partie}."""
    generateur = np.random.default_rng(graine)
    membres: dict[str, list[str]] = defaultdict(list)
    for doc_id, groupe in groupes.items():
        membres[groupe].append(doc_id)
    strate = {g: Counter(types[d] for d in docs).most_common(1)[0][0] for g, docs in membres.items()}
    par_strate: dict[str, list[str]] = defaultdict(list)
    for g, s in strate.items():
        par_strate[s].append(g)
    partie_groupe = tirer(par_strate, proportion_scelle, generateur, "scelle", "developpement")
    if validation > 0:
        dev: dict[str, list[str]] = defaultdict(list)
        for g, p in partie_groupe.items():
            if p == "developpement":
                dev[strate[g]].append(g)
        partie_groupe.update(tirer(dev, validation, generateur, "validation", "train"))
    return {d: partie_groupe[g] for d, g in groupes.items()}


def ecrire_archive(fichiers: dict[str, Path], sortie: Path) -> str:
    """Archive tar déterministe (ordre, dates et propriétaires figés) ; renvoie son SHA-256."""
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(sortie, "w", format=tarfile.USTAR_FORMAT) as archive:
        for doc_id in sorted(fichiers):
            source = fichiers[doc_id]
            donnees = source.read_bytes()
            info = tarfile.TarInfo(name=f"{doc_id}{source.suffix.lower()}")
            info.size, info.mtime, info.mode = len(donnees), 0, 0o444
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            archive.addfile(info, io.BytesIO(donnees))
    return sha256_fichier(sortie)


def verifier_fuites(lignes: list[dict[str, str]], typologie: dict[str, dict[str, str]]) -> list[str]:
    """Contrôles anti-fuite : chaque lien (groupe, copie, quasi-copie, pièce) reste dans une seule partie."""
    erreurs: list[str] = []
    retenues = [rec for rec in lignes if rec["partie"]]
    partie_doc: dict[str, set[str]] = defaultdict(set)
    for rec in retenues:
        partie_doc[rec["document_id"]].add(rec["partie"])
    for doc_id, parties in partie_doc.items():
        if len(parties) > 1:
            erreurs.append(f"copies exactes dans plusieurs parties : {doc_id}")
    for nom, cle in (("groupe", "groupe"), ("sha256", "sha256")):
        parties_par_cle: dict[str, set[str]] = defaultdict(set)
        for rec in retenues:
            parties_par_cle[rec[cle]].add(rec["partie"])
        erreurs += [f"{nom} à cheval sur plusieurs parties : {k[:16]}" for k, p in parties_par_cle.items() if len(p) > 1]
    for ligne in typologie.values():
        for voisin in filter(None, ligne.get("quasi_doublon_de", "").split(";")):
            a, b = partie_doc.get(ligne["document_id"], set()), partie_doc.get(voisin, set())
            if a and b and a != b:
                erreurs.append(f"quasi-copies séparées : {ligne['document_id']} / {voisin}")
    pieces: dict[tuple[str, str], set[str]] = defaultdict(set)
    for rec in retenues:
        pieces[cle_rattachement(rec["chemin_relatif"])].add(rec["partie"])
    erreurs += [f"pièces d'un même mémoire séparées : {cle[1]}" for cle, p in pieces.items() if len(p) > 1]
    for rec in lignes:
        if rec["motif_exclusion"] and rec["partie"]:
            erreurs.append(f"document exclu placé dans une partie : {rec['document_id']}")
    return sorted(set(erreurs))


def decouper(args: argparse.Namespace) -> dict[str, Any]:
    parametres = charger_configuration().section("donnees_reelles")
    proportion = args.proportion_scelle if args.proportion_scelle is not None else parametres["proportion_scelle"]
    graine = args.graine if args.graine is not None else parametres["graine_partage"]
    manifeste = lire_csv(args.manifeste)
    typologie = {rec["chemin_relatif"]: rec for rec in lire_csv(args.typologie)}
    liens = [(rec["document_id_a"], rec["document_id_b"]) for rec in lire_csv(args.liens)] if args.liens else []
    groupes, exclus = construire_groupes(manifeste, typologie, liens)
    types = {rec["document_id"]: rec["type_document"] for rec in typologie.values() if rec["document_id"] in groupes}
    parties = partager(groupes, types, proportion, args.validation, graine)

    lignes = []
    for entree in manifeste:
        doc_id = entree["document_id"]
        lignes.append(
            {
                "document_id": doc_id,
                "chemin_relatif": entree["chemin_relatif"],
                "sha256": entree["sha256"],
                "type_document": typologie.get(entree["chemin_relatif"], {}).get("type_document", ""),
                "groupe": groupes.get(doc_id, ""),
                "partie": parties.get(doc_id, ""),
                "motif_exclusion": exclus.get(doc_id, ""),
            }
        )
    erreurs = verifier_fuites(lignes, {rec["document_id"]: rec for rec in typologie.values()})
    if erreurs:
        raise SystemExit("Fuite détectée, rien n'est écrit :\n" + "\n".join(erreurs))

    args.sortie.mkdir(parents=True, exist_ok=True)
    with open(args.sortie / "splits.csv", "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES_SPLITS)
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    for partie in sorted({p for p in parties.values()}):
        ids = sorted({rec["document_id"] for rec in lignes if rec["partie"] == partie})
        (args.sortie / f"{partie}.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")

    premier_chemin: dict[str, Path] = {}
    sha_doc: dict[str, str] = {}
    for rec in lignes:
        if rec["partie"] == "scelle" and rec["document_id"] not in premier_chemin:
            premier_chemin[rec["document_id"]] = args.entree / rec["chemin_relatif"]
            sha_doc[rec["document_id"]] = rec["sha256"]
    empreinte_archive = ecrire_archive(premier_chemin, args.sortie / NOM_ARCHIVE)
    (args.sortie / f"{NOM_ARCHIVE}.sha256").write_text(f"{empreinte_archive}  {NOM_ARCHIVE}\n", encoding="utf-8")

    effectifs = Counter(parties.values())
    resume = {
        "documents_distincts": len({rec["document_id"] for rec in lignes}),
        "documents_exclus": len(exclus),
        "motifs_exclusion": dict(sorted(Counter(exclus.values()).items())),
        "groupes": len(set(groupes.values())),
        "groupes_de_plusieurs_documents": sum(1 for n in Counter(groupes.values()).values() if n > 1),
        "parties": dict(sorted(effectifs.items())),
        "parties_par_type": {p: dict(sorted(Counter(types[d] for d, q in parties.items() if q == p).items())) for p in sorted(effectifs)},
        "proportion_scelle": proportion,
        "validation": args.validation,
        "graine": graine,
        "archive": NOM_ARCHIVE,
        "sha256_archive_scellee": empreinte_archive,
        "empreinte_lot_scelle": empreinte_lot(list(sha_doc.values())),
        "controles_anti_fuite": "0 erreur",
    }
    if args.bilan:
        args.bilan.parent.mkdir(parents=True, exist_ok=True)
        args.bilan.write_text(json.dumps(resume, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resume


def verifier(args: argparse.Namespace) -> list[str]:
    """Relit splits.csv et l'archive : anti-fuite, contenu et empreinte de l'archive."""
    lignes = lire_csv(args.sortie / "splits.csv")
    typologie = {rec["document_id"]: rec for rec in lire_csv(args.typologie)} if args.typologie else {}
    erreurs = verifier_fuites(lignes, typologie)
    archive = args.sortie / NOM_ARCHIVE
    attendu = (args.sortie / f"{NOM_ARCHIVE}.sha256").read_text(encoding="utf-8").split()[0]
    if sha256_fichier(archive) != attendu:
        erreurs.append("l'empreinte de l'archive scellée a changé")
    with tarfile.open(archive) as flux:
        membres = {PurePosixPath(m.name).stem for m in flux.getmembers()}
    scelles = {rec["document_id"] for rec in lignes if rec["partie"] == "scelle"}
    if membres != scelles:
        erreurs.append(f"archive et liste du lot scellé diffèrent ({len(membres)} contre {len(scelles)})")
    return erreurs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sous = parser.add_subparsers(dest="commande", required=True)
    p = sous.add_parser("decouper")
    p.add_argument("--entree", type=Path, required=True)
    p.add_argument("--manifeste", type=Path, required=True)
    p.add_argument("--typologie", type=Path, required=True)
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--liens", type=Path, help="CSV document_id_a,document_id_b de liens ajoutés à la main")
    p.add_argument("--validation", type=float, default=0.0, help="part du développement mise en validation")
    p.add_argument("--proportion-scelle", type=float)
    p.add_argument("--graine", type=int)
    p.add_argument("--bilan", type=Path, help="bilan JSON publiable (effectifs et empreintes)")
    v = sous.add_parser("verifier")
    v.add_argument("--sortie", type=Path, required=True)
    v.add_argument("--typologie", type=Path)
    args = parser.parse_args()
    if args.commande == "decouper":
        resume = decouper(args)
        print("Parties :", resume["parties"], "| exclus :", resume["documents_exclus"])
        print("SHA-256 de l'archive scellée :", resume["sha256_archive_scellee"])
    else:
        erreurs = verifier(args)
        print("Erreurs :", len(erreurs))
        for e in erreurs:
            print(" ", e)
        raise SystemExit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
