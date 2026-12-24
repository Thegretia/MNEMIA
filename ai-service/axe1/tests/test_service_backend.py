"""Service pour le backend : résultat en mémoire, statuts, types, confiance, photos, délai, paquet installable (D27)."""

import io
import logging
import threading
import tomllib
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest
from PIL import Image

import mnemia_axe1
from commun import delai, journalisation
from commun.config import RACINE_AXE1, charger_configuration
from commun.contrats import valider
from commun.photo import charger_seuils, controler, rectifier
from integration_recette import pipeline
from integration_recette.jeu_demonstration import generer
from mnemia_axe1 import confiance, resultat, service
from mnemia_axe1.filiere import trouver_filiere
from sous_axe_1_1_corpus.scan import rendre_page

FILIERES = [
    {"code": "GL", "name": "Génie Logiciel"},
    {"code": "RT", "name": "Réseaux et Télécommunications"},
    {"code": "IA", "name": "Ingénierie Automobile"},
    {"code": "SSI", "name": "Sécurité des Systèmes d’Information"},
]


@pytest.fixture(scope="module")
def donnees(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("axe1") / "absent"


@pytest.fixture(scope="module")
def srv(donnees: Path) -> service.ServiceAxe1:
    with pytest.MonkeyPatch.context() as m:
        m.setenv("MNEMIA_AXE1_DONNEES", str(donnees))
        return service.ServiceAxe1(charger_configuration())


@pytest.fixture(scope="module")
def pdf(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    dossier = tmp_path_factory.mktemp("demo")
    generer(dossier, 1)
    return next(dossier.glob("*.pdf")).read_bytes()


def test_memoire_reconnu_sans_rien_ecrire(srv: service.ServiceAxe1, pdf: bytes, donnees: Path) -> None:
    r = srv.process(pdf, filename="Mon mémoire.pdf", identifier="0b9f3c1e-2f5b-4a53-9d1c-7f0a54c0e6a1", programs=FILIERES)
    valider(r, "resultat_service")
    assert r["status"] == "succeeded" and r["error_code"] is None
    fiche = r["memory"]
    assert fiche["theme"] and isinstance(fiche["year"], int)
    assert fiche["authors"] and all(p["source_text"] and p["full_name"].split()[0] in p["source_text"] for p in fiche["authors"])
    assert r["model_versions"]["pipeline"] == "v1.2.0" and r["model_versions"]["fallback_used"] is False
    assert {z["field"] for z in r["extraction"]["zones"]} <= {"theme", "authors", "supervisors", "year"}
    assert not donnees.exists()  # ni registre, ni file de vérification, ni catalogue


def test_deux_appels_donnent_le_meme_resultat(srv: service.ServiceAxe1, pdf: bytes) -> None:
    a, b = srv.process(pdf), srv.process(pdf)
    assert {k: v for k, v in a.items() if k != "timings"} == {k: v for k, v in b.items() if k != "timings"}


def test_les_modeles_ne_sont_charges_qu_une_fois(monkeypatch: pytest.MonkeyPatch) -> None:
    appels = []
    monkeypatch.setattr(service, "_instance", None)

    def charger() -> object:
        appels.append(1)
        return object()

    monkeypatch.setattr(service, "ServiceAxe1", charger)
    fils = [threading.Thread(target=service.get_service) for _ in range(4)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()
    assert len(appels) == 1


@pytest.mark.parametrize(
    ("contenu", "code"),
    [
        (b"", "unsupported_type"),
        (b"PK\x03\x04 un docx", "unsupported_type"),
        (b"%PDF-1.4\nrien", "unreadable_pdf"),
        (b"\x89PNG\r\n\x1a\nrien", "unreadable_image"),
    ],
)
def test_document_en_cause(srv: service.ServiceAxe1, contenu: bytes, code: str) -> None:
    r = srv.process(contenu)
    valider(r, "resultat_service")
    assert (r["status"], r["error_code"], r["memory"]) == ("failed", code, None) and r["error_message"]


def test_pdf_chiffre_et_page_demesuree(srv: service.ServiceAxe1, pdf: bytes) -> None:
    from pypdf import PdfReader, PdfWriter

    chiffre, geant = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf))), PdfWriter()
    chiffre.encrypt("secret", algorithm="RC4-128")
    geant.add_blank_page(14000, 14000)
    for ecrivain, code in ((chiffre, "encrypted_pdf"), (geant, "page_too_large")):
        flux = io.BytesIO()
        ecrivain.write(flux)
        assert srv.process(flux.getvalue())["error_code"] == code


def test_autre_document(srv: service.ServiceAxe1, pdf: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    vrai = service.traiter_document

    def autre(*arguments: Any) -> dict[str, Any]:
        r = vrai(*arguments)
        r["prediction"]["classification"]["label_predit"] = "autre"
        return {**r, "extraction": None}

    monkeypatch.setattr(service, "traiter_document", autre)
    r = srv.process(pdf)
    valider(r, "resultat_service")
    assert (r["status"], r["memory"]) == ("not_recognized", None)
    assert r["extraction"]["classification_scores"]["label"] == "other"


def _panne(monkeypatch: pytest.MonkeyPatch, versions: set[str]) -> None:
    vrai = service.traiter_document

    def fragile(doc_id: str, chemin: Path, modeles: Any, *reste: Any) -> dict[str, Any]:
        if modeles.version in versions:
            raise RuntimeError("panne simulée")
        return vrai(doc_id, chemin, modeles, *reste)

    monkeypatch.setattr(service, "traiter_document", fragile)


def test_secours_puis_erreur_technique(srv: service.ServiceAxe1, pdf: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    _panne(monkeypatch, {"v1.2.0"})
    r = srv.process(pdf)
    assert r["model_versions"]["pipeline"] == "v1.0.0" and r["model_versions"]["fallback_used"] is True
    assert "fallback_version" in {m["code"] for m in r["review_reasons"]}
    _panne(monkeypatch, {"v1.0.0"})
    with pytest.raises(mnemia_axe1.TechnicalError):
        srv.process(pdf)


def test_delai_depasse_sans_passer_par_le_secours(srv: service.ServiceAxe1, pdf: bytes, monkeypatch: pytest.MonkeyPatch) -> None:
    def lent(*_: Any) -> None:
        with delai.lecture_bornee():
            pass

    monkeypatch.setattr(service, "traiter_document", lent)
    monkeypatch.setattr(srv, "max_seconds", 0.0)
    r = srv.process(pdf)
    assert (r["status"], r["error_code"]) == ("failed", "processing_timeout")


def test_delai_de_tesseract_traduit() -> None:
    with delai.limiter(5), pytest.raises(delai.DelaiDepasse), delai.lecture_bornee() as reste:
        assert 0 < reste <= 5
        raise RuntimeError(delai.MESSAGE_TESSERACT)
    with delai.lecture_bornee() as reste:  # hors service, aucun délai
        assert reste == 0


def test_tesseract_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service.pytesseract, "get_languages", lambda config="": ["eng", "osd"])
    with pytest.raises(mnemia_axe1.TechnicalError, match="fra"):
        service.ServiceAxe1()


def test_identifiant_refuse(srv: service.ServiceAxe1, pdf: bytes) -> None:
    with pytest.raises(ValueError, match="identifiant"):
        srv.process(pdf, identifier="../../etc/passwd")


def test_le_nom_du_fichier_n_est_pas_journalise(srv: service.ServiceAxe1, pdf: bytes, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        r = srv.process(pdf, filename="Memoire_de_ALPHA_Beta.pdf")
    assert "ALPHA" not in caplog.text and r["memory"]["authors"][0]["full_name"] not in caplog.text


def test_la_bibliotheque_ne_regle_pas_les_journaux(monkeypatch: pytest.MonkeyPatch) -> None:
    appels: list[Any] = []
    monkeypatch.setattr(logging, "basicConfig", lambda **k: appels.append(k))
    journalisation.configurer_journal("essai")
    assert appels == []


def test_texte_enregistrable_et_source_par_personne() -> None:
    assert resultat.propre("a\x00b\fc\ud800\r\nd") == "ab\nc\nd"
    brut = "Rédigé par :\nALPHA Béta, 21G00000\nGAMMA\nDelta Epsilon"
    assert resultat.texte_source("ALPHA Beta", brut) == "ALPHA Béta, 21G00000"
    assert resultat.texte_source("GAMMA Delta Epsilon", brut) == "GAMMA\nDelta Epsilon"
    assert resultat.texte_source("ZETA Eta", brut) is None
    assert resultat._annee("1789") is None and resultat._annee("") is None and resultat._annee("2025") == 2025
    assert resultat._personnes(["X" * 181, "ALPHA Beta"], brut)[0]["full_name"] == "ALPHA Beta"


def test_un_texte_natif_n_a_plus_une_confiance_de_un() -> None:
    natif = confiance.fiabilite("theme", "Un thème de mémoire", "native", 1.0, "libelle", [])
    scan = confiance.fiabilite("theme", "Un thème de mémoire", "scan", 0.6, "libelle", [])
    position = confiance.fiabilite("theme", "Un thème de mémoire", "native", 1.0, "position", [])
    assert natif is not None and scan is not None and position is not None
    assert natif < 1 and scan < natif and position < natif
    assert confiance.etat("Un thème", position) == "incertain" and confiance.etat(None, None) == "vide"


def test_anomalies_visibles() -> None:
    assert [s["code"] for s in confiance.signaux("theme", "Mémoire")] == ["theme_too_short"]
    assert [s["code"] for s in confiance.signaux("supervisors", [{"full_name": "ALPHA"}])] == ["single_word_name"]
    assert [s["code"] for s in confiance.signaux("year", 1903)] == ["unlikely_year"]
    assert confiance.signaux("year", 2024) == [] and confiance.signaux("theme", None) == []


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("Option : Génie Logiciel (GLO)", "GL"),
        ("OPTION : GENIE RESEAU ET\nTELECOMMUNICATION", "RT"),
        ("Département de Génie Logiciel\nOption : Sécurité des Systèmes d'Informations", "SSI"),
        ("Apport de l'IA dans le diagnostic", None),
        ("Option : IA", "IA"),
        ("Option : Génie Logiciel\nOption : Réseaux et Télécommunications", None),
        ("Option : Cybersécurité", None),
    ],
)
def test_filiere(texte: str, attendu: str | None) -> None:
    trouvee = trouver_filiere(texte, FILIERES)
    assert (trouvee["code"] if trouvee else None) == attendu


def _photo(pdf: bytes, tmp_path: Path, flou: float = 0.0) -> bytes:
    """Couverture posée de biais sur une table sombre."""
    chemin = tmp_path / "couverture.pdf"
    chemin.write_bytes(pdf)
    page: Any = (np.asarray(rendre_page(chemin, 250, 0).convert("RGB")) * 0.88).astype(np.uint8)
    h, w = page.shape[:2]
    haut, large = int(h * 1.25), int(w * 1.3)
    x, y = (large - w) / 2, (haut - h) / 2
    coins = np.array([[x + 60, y + 30], [x + w - 40, y - 40], [x + w + 50, y + h + 20], [x - 30, y + h - 50]], np.float32)
    matrice = cv2.getPerspectiveTransform(np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32), coins)
    masque = cv2.warpPerspective(np.full((h, w), 255, np.uint8), matrice, (large, haut))
    scene: Any = np.where(masque[..., None] > 127, cv2.warpPerspective(page, matrice, (large, haut), flags=cv2.INTER_CUBIC), 70).astype(
        np.uint8
    )
    if flou:
        scene = cv2.GaussianBlur(scene, (0, 0), flou)
    flux = io.BytesIO()
    Image.fromarray(scene).save(flux, "JPEG", quality=92)
    return flux.getvalue()


def test_photo_de_biais_redressee_et_lue(srv: service.ServiceAxe1, pdf: bytes, tmp_path: Path) -> None:
    r = srv.process(_photo(pdf, tmp_path), filename="photo.jpg")
    valider(r, "resultat_service")
    assert r["document"]["support"] == "photo" and r["document"]["image_quality"]["straightened"] is True
    assert r["status"] == "succeeded" and r["memory"]["theme"] == srv.process(pdf)["memory"]["theme"]


def test_photo_floue_refusee_avec_un_conseil(srv: service.ServiceAxe1, pdf: bytes, tmp_path: Path) -> None:
    r = srv.process(_photo(pdf, tmp_path, flou=5))
    valider(r, "resultat_service")
    assert (r["status"], r["error_code"]) == ("failed", "image_quality")
    assert r["error_message"].startswith("L'image est floue.") and "mise au point" in r["error_message"]


def test_page_scannee_blanche_ni_redressee_ni_refusee(pdf: bytes, tmp_path: Path) -> None:
    (tmp_path / "c.pdf").write_bytes(pdf)
    image, seuils = rendre_page(tmp_path / "c.pdf", 250, 0).convert("RGB"), charger_seuils()
    page = rectifier(image, seuils)
    assert not page.redressee and controler(max(image.size), page, seuils)["decision"] == "accepte"


def test_pages_au_format_de_l_index(srv: service.ServiceAxe1, pdf: bytes) -> None:
    lu = srv.read_pages(pdf)
    assert [p["page_number"] for p in lu["pages"]] == list(range(1, len(lu["pages"]) + 1)) and lu["pages"][0]["text"]
    assert set(lu["pages"][0]) == {"page_number", "text"} and all(isinstance(v, str) for v in lu["model_versions"].values())


def test_page_de_garde_au_format_de_la_recherche(srv: service.ServiceAxe1, pdf: bytes) -> None:
    lu = srv.read_cover(pdf)
    assert set(lu) == {"texte", "annee"} and lu["texte"]


def test_le_pipeline_rend_ses_motifs_sans_file(srv: service.ServiceAxe1, pdf: bytes, tmp_path: Path) -> None:
    (tmp_path / "d.pdf").write_bytes(pdf)
    sans = pipeline.traiter_document("MNM-000001", tmp_path / "d.pdf", srv.modeles, srv.config, tmp_path, None)
    file = tmp_path / "file.jsonl"
    avec = pipeline.traiter_document("MNM-000001", tmp_path / "d.pdf", srv.modeles, srv.config, tmp_path, file)
    lignes = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    assert sans["motifs"] == avec["motifs"] and len(lignes) == len(sans["motifs"])


def test_paquet_dependances_reduites() -> None:
    projet = tomllib.loads((RACINE_AXE1 / "pyproject.toml").read_text(encoding="utf-8"))
    lignes = (RACINE_AXE1 / "requirements-service.txt").read_text(encoding="utf-8").splitlines()
    service_ = {x.split("==")[0].lower(): x.split("==")[1] for x in lignes if "==" in x and not x.startswith("#")}
    axe = (RACINE_AXE1 / "requirements.txt").read_text(encoding="utf-8").lower()
    assert projet["project"]["name"] == "mnemia-axe1"
    assert not {"easyocr", "ultralytics", "pymupdf", "pytest"} & set(service_)
    # The HTTP wrapper has service-only packages (FastAPI/Uvicorn/multipart).
    # The shared inference runtime must match the training environment exactly.
    service_only = {"fastapi", "uvicorn", "python-multipart"}
    shared = service_.keys() - service_only
    assert service_only <= service_.keys()
    assert all(f"{nom}=={service_[nom]}" in axe for nom in shared)
