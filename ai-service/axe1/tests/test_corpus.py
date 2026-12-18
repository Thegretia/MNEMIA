import random
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from sous_axe_1_1_corpus.contenu import generer_contenu, nom_fictif
from sous_axe_1_1_corpus.decoupage import tirer_test, verifier_absence_fuite
from sous_axe_1_1_corpus.doublons import normaliser_signature_texte, regrouper
from sous_axe_1_1_corpus.rendu_pdf import construire_pdf_numerique
from sous_axe_1_1_corpus.scan import tourner_boite


def test_contenu_deterministe() -> None:
    a = generer_contenu("memoire", random.Random(5), (2010, 2020), 0.8)
    b = generer_contenu("memoire", random.Random(5), (2010, 2020), 0.8)
    assert a == b
    assert 2010 <= a.annee <= 2020
    assert a.auteurs and a.encadrants


def test_nom_fictif_forme() -> None:
    nom, prenom = nom_fictif(random.Random(1)).split(" ")
    assert nom.isupper() and prenom[0].isupper()


def test_rendu_produit_quatre_zones(tmp_path: Path) -> None:
    generateur = random.Random(3)
    contenu = generer_contenu("memoire", generateur, (2010, 2020), 1.0)
    rendu = construire_pdf_numerique(contenu, tmp_path / "d.pdf", 4, generateur)
    assert set(rendu.zones) == {"THEME", "AUTEURS", "ENCADRANTS", "ANNEE"}
    assert rendu.page_resume is not None
    for x0, y0, x1, y1 in rendu.zones.values():
        assert 0 <= x0 < x1 <= 595.3 and 0 <= y0 < y1 <= 841.9


def test_rotation_de_boite_suit_pil() -> None:
    image = Image.new("L", (400, 300), 255)
    image.paste(0, (100, 120, 200, 160))
    angle = 2.0
    tournee = np.asarray(image.rotate(angle, fillcolor=255))
    ys, xs = np.where(tournee < 128)
    attendue = tourner_boite([100, 120, 200, 160], angle, 400, 300)
    assert attendue[0] == pytest.approx(xs.min(), abs=2)
    assert attendue[1] == pytest.approx(ys.min(), abs=2)
    assert attendue[2] == pytest.approx(xs.max() + 1, abs=2)
    assert attendue[3] == pytest.approx(ys.max() + 1, abs=2)


def test_doublons_par_empreinte_et_texte() -> None:
    documents = [{"doc_id": f"MNM-00000{i}", "sha256": h} for i, h in enumerate(["a", "a", "b", "c"], start=1)]
    distances = {("MNM-000003", "MNM-000004"): 0.01, ("MNM-000001", "MNM-000003"): 0.5}
    groupes, paires = regrouper(documents, distances, 0.05)
    assert groupes["MNM-000001"] == groupes["MNM-000002"]
    assert groupes["MNM-000003"] == groupes["MNM-000004"]
    assert groupes["MNM-000001"] != groupes["MNM-000003"]
    assert len(paires) == 2


def test_signature_texte_insensible_aux_accents() -> None:
    assert normaliser_signature_texte("Mémoire  de\nMaster !") == "memoire de master"


def test_test_scelle_ne_coupe_pas_un_groupe() -> None:
    documents = [
        {"doc_id": f"MNM-{i:06d}", "label": "memoire" if i % 2 else "autre", "type_pdf": "scan" if i % 3 else "numerique"}
        for i in range(1, 61)
    ]
    groupes = {d["doc_id"]: f"G-{(int(d['doc_id'][4:]) + 1) // 2:06d}" for d in documents}
    test = tirer_test(documents, groupes, 0.15, 0)
    cotes = {d["doc_id"]: "test" if d["doc_id"] in test else "dev" for d in documents}
    verifier_absence_fuite(groupes, cotes)
    assert 0 < len(test) < 60


def test_fuite_detectee() -> None:
    with pytest.raises(RuntimeError):
        verifier_absence_fuite({"a": "G1", "b": "G1"}, {"a": "test", "b": "dev"})


def test_pdf_scan_identique_a_chaque_generation(tmp_path: Path) -> None:
    """Deux générations du même scan donnent les mêmes octets (dates du PDF figées)."""
    import hashlib
    import time

    from reportlab.pdfgen.canvas import Canvas

    from sous_axe_1_1_corpus.scan import ParametresDegradation, construire_pdf_scan

    source = tmp_path / "num.pdf"
    toile = Canvas(str(source), invariant=1)
    toile.drawString(100, 700, "Page de test")
    toile.save()
    parametres = ParametresDegradation.tirer(random.Random(3))
    construire_pdf_scan(source, tmp_path / "a" / "MNM-000001.pdf", 100, parametres, 7)
    time.sleep(1.1)  # l'heure courante changerait l'empreinte si les dates n'étaient pas figées
    construire_pdf_scan(source, tmp_path / "b" / "MNM-000001.pdf", 100, parametres, 7)
    empreintes = {hashlib.sha256((tmp_path / n / "MNM-000001.pdf").read_bytes()).hexdigest() for n in ("a", "b")}
    assert len(empreintes) == 1
