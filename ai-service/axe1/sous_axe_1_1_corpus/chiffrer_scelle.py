"""Chiffrement de l'archive du test scellé, comme l'exige l'énoncé (section 5).

L'archive tar du test scellé est chiffrée par AES-256-GCM, avec une clé
dérivée du mot de passe par scrypt. Le mot de passe est remis à
l'enseignante ; seules les empreintes SHA-256 de l'archive en clair et de
l'archive chiffrée sont publiées dans le dépôt.

Le mot de passe n'est jamais passé en argument de commande (il resterait dans
l'historique du terminal) : il est lu au clavier, ou dans la variable
d'environnement ``MNEMIA_MOT_DE_PASSE_SCELLE`` pour Colab.

Contrôles :

* avant le chiffrement, l'empreinte de l'archive en clair doit être celle publiée
  dans ``scelle/test_scelle_v1.sha256`` ;
* au déchiffrement, l'étiquette GCM authentifie l'en-tête et le contenu, puis
  l'empreinte de l'archive restituée est comparée à celle publiée.

Format du fichier chiffré : ligne magique, en-tête JSON sur une ligne (paramètres
scrypt, sel, nonce), contenu chiffré, étiquette GCM de 16 octets. L'en-tête est
authentifié comme donnée associée.

Usage :

``python -m sous_axe_1_1_corpus.chiffrer_scelle chiffrer --archive <test_scelle_v1.tar>``
``python -m sous_axe_1_1_corpus.chiffrer_scelle verifier --chiffre <test_scelle_v1.tar.chiffre>``
``python -m sous_axe_1_1_corpus.chiffrer_scelle dechiffrer --chiffre <fichier> --sortie <test_scelle_v1.tar>``
"""

from __future__ import annotations

import argparse
import base64
import getpass
import json
import os
import secrets
from pathlib import Path
from typing import Any, BinaryIO

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from sous_axe_1_1_corpus.decoupage import FICHIER_EMPREINTE_PUBLIEE

MAGIQUE = b"MNEMIA-SCELLE-AES256GCM-1\n"
TAILLE_ETIQUETTE = 16
TAILLE_BLOC = 1 << 20
LONGUEUR_MIN_MOT_DE_PASSE = 16
VARIABLE_MOT_DE_PASSE = "MNEMIA_MOT_DE_PASSE_SCELLE"
# Paramètres scrypt : 2^17 itérations, environ 128 Mo de mémoire et moins d'une seconde sur un portable.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 1 << 17, 8, 1
SUFFIXE_CHIFFRE = ".chiffre"
# Bornes acceptées à la lecture d'un en-tête : un fichier fourni ne doit pas pouvoir imposer un scrypt
# de plusieurs gigaoctets (déni de service) ni des paramètres trop faibles.
SCRYPT_N_MIN, SCRYPT_N_MAX = 1 << 10, 1 << 20
SCRYPT_R_MAX, SCRYPT_P_MAX = 16, 4
MEMOIRE_SCRYPT_MAX = 1 << 30  # 128 * n * r octets
TAILLE_SEL, TAILLE_NONCE = 16, 12
MODE_PRIVE = 0o600
journal = configurer_journal("chiffrer_scelle")


class ErreurScelle(RuntimeError):
    """Empreinte différente de celle publiée, fichier altéré ou mot de passe erroné."""


def empreinte_publiee(fichier: Path) -> str:
    """Première colonne d'un fichier au format ``sha256sum``."""
    return fichier.read_text(encoding="utf-8").split()[0].strip()


def fichier_empreinte_chiffree(fichier_clair: Path = FICHIER_EMPREINTE_PUBLIEE) -> Path:
    """``test_scelle_v1.sha256`` donne ``test_scelle_v1.chiffre.sha256``, à côté du fichier publié."""
    return fichier_clair.with_name(fichier_clair.name.removesuffix(".sha256") + SUFFIXE_CHIFFRE + ".sha256")


def _ouvrir_prive(chemin: Path) -> BinaryIO:
    """Crée le fichier en 0o600 dès sa création (pas de fenêtre où le clair serait lisible par d'autres)."""
    descripteur = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, MODE_PRIVE)
    os.chmod(chemin, MODE_PRIVE)
    return os.fdopen(descripteur, "wb")


def _valider_entete(entete: Any) -> tuple[bytes, bytes, int, int, int]:
    """Contrôle type, longueurs et bornes de l'en-tête avant toute dérivation de clé."""
    try:
        kdf = entete["kdf"]
        n, r, p = kdf["n"], kdf["r"], kdf["p"]
        sel = base64.b64decode(kdf["sel"], validate=True)
        nonce = base64.b64decode(entete["nonce"], validate=True)
        nom_kdf, algorithme = kdf["nom"], entete["algorithme"]
    except (KeyError, TypeError, ValueError) as erreur:
        raise ErreurScelle("en-tête illisible ou incomplet") from erreur
    if algorithme != "AES-256-GCM" or nom_kdf != "scrypt":
        raise ErreurScelle("algorithme non pris en charge")
    if not all(type(v) is int for v in (n, r, p)):
        raise ErreurScelle("paramètres scrypt invalides")
    if not (SCRYPT_N_MIN <= n <= SCRYPT_N_MAX and n & (n - 1) == 0):
        raise ErreurScelle("paramètre scrypt n hors bornes")
    if not (1 <= r <= SCRYPT_R_MAX and 1 <= p <= SCRYPT_P_MAX) or 128 * n * r > MEMOIRE_SCRYPT_MAX:
        raise ErreurScelle("paramètres scrypt hors bornes")
    if len(sel) != TAILLE_SEL or len(nonce) != TAILLE_NONCE:
        raise ErreurScelle("sel ou nonce de longueur invalide")
    return sel, nonce, n, r, p


def _cle(mot_de_passe: str, sel: bytes, n: int, r: int, p: int) -> bytes:
    return Scrypt(salt=sel, length=32, n=n, r=r, p=p).derive(mot_de_passe.encode("utf-8"))


def _copier(source: BinaryIO, cible: BinaryIO, transformation: Any, reste: int | None = None) -> None:
    """Copie ``source`` vers ``cible`` par blocs, à travers ``transformation.update`` ; ``reste`` borne la lecture."""
    while reste is None or reste > 0:
        bloc = source.read(TAILLE_BLOC if reste is None else min(TAILLE_BLOC, reste))
        if not bloc:
            break
        if reste is not None:
            reste -= len(bloc)
        cible.write(transformation.update(bloc))


def chiffrer(archive: Path, sortie: Path, mot_de_passe: str, empreinte_attendue: str | None) -> str:
    """Chiffre ``archive`` dans ``sortie`` et renvoie l'empreinte SHA-256 du fichier chiffré."""
    if len(mot_de_passe) < LONGUEUR_MIN_MOT_DE_PASSE:
        raise ErreurScelle(f"mot de passe trop court : {LONGUEUR_MIN_MOT_DE_PASSE} caractères au moins")
    empreinte_clair = sha256_fichier(archive)
    if empreinte_attendue is not None and empreinte_clair != empreinte_attendue:
        raise ErreurScelle("l'archive en clair n'a pas l'empreinte publiée : chiffrement refusé")
    sel, nonce = secrets.token_bytes(TAILLE_SEL), secrets.token_bytes(TAILLE_NONCE)
    entete = {
        "algorithme": "AES-256-GCM",
        "kdf": {"nom": "scrypt", "n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P, "sel": base64.b64encode(sel).decode()},
        "nonce": base64.b64encode(nonce).decode(),
        "sha256_clair": empreinte_clair,
        "nom_clair": archive.name,
    }
    ligne_entete = (json.dumps(entete, sort_keys=True) + "\n").encode("utf-8")
    chiffreur = Cipher(algorithms.AES(_cle(mot_de_passe, sel, SCRYPT_N, SCRYPT_R, SCRYPT_P)), modes.GCM(nonce)).encryptor()
    chiffreur.authenticate_additional_data(MAGIQUE + ligne_entete)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with archive.open("rb") as source, _ouvrir_prive(sortie) as cible:
        cible.write(MAGIQUE + ligne_entete)
        _copier(source, cible, chiffreur)
        cible.write(chiffreur.finalize())
        cible.write(chiffreur.tag)
    return sha256_fichier(sortie)


def lire_entete(chiffre: Path) -> tuple[dict[str, Any], int]:
    """En-tête et position du premier octet chiffré."""
    with chiffre.open("rb") as flux:
        if flux.read(len(MAGIQUE)) != MAGIQUE:
            raise ErreurScelle("fichier non reconnu : ligne magique absente")
        ligne = flux.readline(1 << 16)
        try:
            entete = json.loads(ligne.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as erreur:
            raise ErreurScelle("en-tête illisible") from erreur
        return entete, len(MAGIQUE) + len(ligne)


def dechiffrer(chiffre: Path, sortie: Path, mot_de_passe: str, empreinte_attendue: str | None) -> str:
    """Restitue l'archive en clair ; renvoie son empreinte. Rien n'est laissé sur le disque en cas d'échec.

    Deux passes : la première authentifie tout le contenu (étiquette GCM) sans rien écrire, la seconde
    écrit le clair. Ainsi, un fichier altéré ou un mauvais mot de passe ne produit jamais de clair sur le disque.
    """
    entete, debut = lire_entete(chiffre)
    sel, nonce, n, r, p = _valider_entete(entete)
    taille = chiffre.stat().st_size
    if taille < debut + TAILLE_ETIQUETTE:
        raise ErreurScelle("fichier tronqué")
    cle = _cle(mot_de_passe, sel, n, r, p)
    with chiffre.open("rb") as flux:
        entete_brut = flux.read(debut)
        flux.seek(taille - TAILLE_ETIQUETTE)
        etiquette = flux.read(TAILLE_ETIQUETTE)

        def nouveau_dechiffreur() -> Any:
            d = Cipher(algorithms.AES(cle), modes.GCM(nonce, etiquette)).decryptor()
            d.authenticate_additional_data(entete_brut)
            return d

        class _Puits:
            def write(self, _octets: bytes) -> None:  # le clair de la passe de contrôle est jeté
                return None

        try:
            flux.seek(debut)
            controle = nouveau_dechiffreur()
            _copier(flux, _Puits(), controle, taille - TAILLE_ETIQUETTE - debut)  # type: ignore[arg-type]
            controle.finalize()
        except Exception as erreur:
            raise ErreurScelle("authentification refusée : mot de passe erroné ou fichier altéré") from erreur
        temporaire = sortie.with_name(sortie.name + ".partiel")
        try:
            flux.seek(debut)
            dechiffreur = nouveau_dechiffreur()
            with _ouvrir_prive(temporaire) as cible:
                _copier(flux, cible, dechiffreur, taille - TAILLE_ETIQUETTE - debut)
                cible.write(dechiffreur.finalize())
        except Exception as erreur:
            temporaire.unlink(missing_ok=True)
            raise ErreurScelle("authentification refusée : mot de passe erroné ou fichier altéré") from erreur
    empreinte = sha256_fichier(temporaire)
    attendue = empreinte_attendue or entete["sha256_clair"]
    if empreinte != attendue:
        temporaire.unlink()
        raise ErreurScelle("archive restituée différente de l'empreinte publiée")
    temporaire.replace(sortie)
    return empreinte


def _mot_de_passe(confirmer: bool) -> str:
    if valeur := os.environ.get(VARIABLE_MOT_DE_PASSE):
        return valeur
    saisi = getpass.getpass("Mot de passe du test scellé : ")
    if confirmer and getpass.getpass("Confirmation : ") != saisi:
        raise ErreurScelle("les deux saisies diffèrent")
    return saisi


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = analyseur.add_subparsers(dest="commande", required=True)
    a = sous.add_parser("chiffrer")
    a.add_argument("--archive", type=Path, required=True)
    a.add_argument("--sortie", type=Path, default=None, help="par défaut : <archive>.chiffre")
    a.add_argument("--empreinte-publiee", type=Path, default=FICHIER_EMPREINTE_PUBLIEE)
    v = sous.add_parser("verifier")
    v.add_argument("--chiffre", type=Path, required=True)
    v.add_argument("--empreinte-chiffree", type=Path, default=fichier_empreinte_chiffree())
    d = sous.add_parser("dechiffrer")
    d.add_argument("--chiffre", type=Path, required=True)
    d.add_argument("--sortie", type=Path, required=True)
    d.add_argument("--empreinte-publiee", type=Path, default=FICHIER_EMPREINTE_PUBLIEE)
    arguments = analyseur.parse_args()
    if arguments.commande == "chiffrer":
        sortie = arguments.sortie or arguments.archive.with_name(arguments.archive.name + SUFFIXE_CHIFFRE)
        empreinte = chiffrer(arguments.archive, sortie, _mot_de_passe(True), empreinte_publiee(arguments.empreinte_publiee))
        fichier = fichier_empreinte_chiffree(arguments.empreinte_publiee)
        fichier.write_text(f"{empreinte}  {sortie.name}\n", encoding="utf-8")
        journal.info("archive chiffrée : %s ; empreinte écrite dans %s, à commiter avant toute évaluation", sortie, fichier)
    elif arguments.commande == "verifier":
        if sha256_fichier(arguments.chiffre) != empreinte_publiee(arguments.empreinte_chiffree):
            raise ErreurScelle("l'archive chiffrée n'a pas l'empreinte publiée")
        journal.info("archive chiffrée conforme à l'empreinte publiée")
    else:
        dechiffrer(arguments.chiffre, arguments.sortie, _mot_de_passe(False), empreinte_publiee(arguments.empreinte_publiee))
        journal.info("archive restituée et conforme : %s", arguments.sortie)


if __name__ == "__main__":
    main()
