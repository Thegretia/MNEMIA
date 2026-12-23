"""Résumé des vrais mémoires, numérotation automatique et zones bornées (v1.2.0, D25)."""

import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from commun.config import charger_configuration
from commun.corpus import FICHIER_REGISTRE, RegistreIdentifiants
from integration_recette import pipeline
from sous_axe_1_4_extraction.resume_reel import chercher_resume, entetes, titre_en_tete

PHRASE = "Ce mémoire présente une plateforme fictive de gestion des salles et mesure son usage pendant un semestre complet"
COUVERTURE = ["UNIVERSITE FICTIVE", "THEME : UNE PLATEFORME", "2025"]


def _texte(pages: list[list[str]]) -> str | None:
    trouve = chercher_resume(pages)
    return " ".join(trouve[1]) if trouve else None


@pytest.mark.parametrize("titre", ["RESUME", "Résumé", "R É S U M É", "III. RESUME", "2 Résumé"])
def test_titres_reconnus(titre: str) -> None:
    assert _texte([COUVERTURE, [titre, PHRASE, PHRASE + ".", "Mots-clés : salles"]]) == f"{PHRASE} {PHRASE}."


def test_titre_suivi_du_texte() -> None:
    assert titre_en_tete([f"Résumé : {PHRASE}"]) == (0, "resume", PHRASE)


def test_ligne_de_sommaire_ignoree() -> None:
    assert titre_en_tete(["RESUME ........................ vi"]) is None
    assert (
        _texte([COUVERTURE, ["RESUME", "Introduction ........... 1", "Conclusion ............. 50", "Annexes ...... 60", "Fin ...... 70"]])
        is None
    )


def test_page_loin_dans_le_document() -> None:
    pages = [COUVERTURE, *[[f"Remerciements {i}", "merci"] for i in range(13)], ["RESUME", PHRASE, PHRASE + "."]]
    assert _texte(pages) == f"{PHRASE} {PHRASE}."


def test_resume_sur_deux_pages_et_entetes_retires() -> None:
    haut, bas = "Mémoire de fin d'études fictif", "Rédigé par ALPHA Beta Page "
    suite = "puis la page suivante termine la phrase et le résumé."
    pages = [
        COUVERTURE,
        [haut, "DEDICACE", "à ma famille", bas + "i"],
        [haut, "RESUME", PHRASE, PHRASE, bas + "2"],
        [haut, suite, "Mots clés : salles", bas + "3"],
        [haut, "ABSTRACT", PHRASE, PHRASE, bas + "4"],
    ]
    assert "memoiredefindetudesfictif" in entetes(pages)
    assert _texte(pages) == f"{PHRASE} {PHRASE} {suite}"


def test_page_suivante_etrangere_non_ajoutee() -> None:
    assert _texte([COUVERTURE, ["RESUME", PHRASE, PHRASE + "."], ["Le contexte de ce travail est autre."]]) == f"{PHRASE} {PHRASE}."
    assert _texte([COUVERTURE, ["RESUME", PHRASE, PHRASE], ["LISTE DES FIGURES", "Figure 1"]]) == f"{PHRASE} {PHRASE}"


def test_francais_avant_abstract_et_abstract_a_defaut() -> None:
    anglais = "This fictional report describes a room management platform and measures its use over one full semester of work"
    pages = [COUVERTURE, ["ABSTRACT", anglais, anglais + ".", "Keywords: rooms"], ["RESUME", PHRASE, PHRASE + "."]]
    assert _texte(pages) == f"{PHRASE} {PHRASE}."
    assert _texte(pages[:2]) == f"{anglais} {anglais}."


def test_document_sans_couverture_qui_commence_par_son_resume() -> None:
    assert _texte([["Résumé", PHRASE, PHRASE + "."], ["Abstract", PHRASE, PHRASE]]) == f"{PHRASE} {PHRASE}."


def test_zone_hors_page_ramenee_dans_la_page() -> None:
    dedans = {"classe": "ANNEE", "x0": 1.0, "y0": 2.0, "x1": 3.0, "y1": 4.0}
    dehors = {"classe": "THEME", "x0": 21.8, "y0": -0.2, "x1": 120.0, "y1": 40.0}
    bornees = pipeline.borner_zones([dedans, dehors, {**dehors, "x0": 200.0, "x1": 210.0}], 100, 100)
    assert bornees[0] is dedans and bornees[1] == {**dehors, "y0": 0.0, "x1": 100.0} and len(bornees) == 2


def _executer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, automatique: bool) -> tuple[list[dict[str, str]], dict[str, Any]]:
    monkeypatch.setenv("MNEMIA_AXE1_DONNEES", str(tmp_path / "donnees"))
    vide = {"valeur": "", "brut": "", "confiance": None}
    personnes: dict[str, Any] = {"valeur": [], "brut": "", "confiance": None}
    champs = {"theme": vide, "auteurs": personnes, "encadrants": personnes, "annee": vide, "resume": vide}

    def traiter(doc_id: str, *_: Any) -> dict[str, Any]:
        prediction = {"doc_id": doc_id, "classification": {"label_predit": "memoire"}}
        extraction = {"doc_id": doc_id, "source": "natif", "champs": champs}
        return {
            "prediction": prediction,
            "extraction": extraction,
            "temps_cpu_s": 0.1,
            "etapes_cpu_s": {},
            "nb_pages": 1,
            "type_pdf": "numerique",
        }

    ecrire = pipeline.ecrire_json
    monkeypatch.setattr(pipeline, "charger_version", lambda *_: SimpleNamespace(version="v", numerotation_automatique=automatique))
    monkeypatch.setattr(pipeline, "traiter_document", traiter)
    monkeypatch.setattr(pipeline, "ecrire_json", lambda chemin, donnees, **_: ecrire(chemin, donnees))
    pdf = tmp_path / "Mon mémoire final (2).pdf"
    pdf.write_bytes(b"%PDF-1")
    pipeline.executer([pdf], tmp_path / "sorties", charger_configuration(), alimenter_file=False)
    with (tmp_path / "sorties" / "catalogue.csv").open(encoding="utf-8", newline="") as flux:
        lignes = list(csv.DictReader(flux))
    return lignes, json.loads((tmp_path / "sorties" / "erreurs.json").read_text(encoding="utf-8"))


def test_un_fichier_au_nom_quelconque_donne_une_ligne(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lignes, erreurs = _executer(tmp_path, monkeypatch, automatique=True)
    assert [(x["doc_id"], x["filename"]) for x in lignes] == [("MNM-400001", "Mon mémoire final (2).pdf")]
    assert erreurs["documents_en_erreur"] == 0
    encore, _ = _executer(tmp_path, monkeypatch, automatique=True)
    assert encore[0]["doc_id"] == "MNM-400001"  # même contenu, même identifiant


def test_version_figee_ne_numerote_pas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lignes, erreurs = _executer(tmp_path, monkeypatch, automatique=False)
    assert lignes == [] and erreurs["erreurs"][0]["erreur"] == "IdentifiantHorsContrat"
    assert not (tmp_path / "donnees" / FICHIER_REGISTRE).exists()


def test_envois_simultanes_sans_identifiant_partage(tmp_path: Path) -> None:
    empreintes = [f"{i:064x}" for i in range(40)]
    with ThreadPoolExecutor(8) as bassin:
        list(bassin.map(lambda sha: RegistreIdentifiants.reserver(tmp_path / FICHIER_REGISTRE, [sha]), empreintes))
    assert len(set(RegistreIdentifiants(tmp_path / FICHIER_REGISTRE).par_sha.values())) == 40


def test_manifestes_des_versions() -> None:
    v100, v120 = (pipeline.lire_manifeste(v)["composants"] for v in ("v1.0.0", "v1.2.0"))
    assert "entree" not in v100 and "resume_etendu" not in v100["extraction"]
    assert v120["entree"]["numerotation_automatique"] is True and v120["extraction"]["resume_etendu"] is True
