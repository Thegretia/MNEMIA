"""MED-18 : délai sur chaque appel Tesseract, fils limités sous verrou, résultat de lecture réutilisé."""

import os
import threading

import numpy as np

from commun import tesseract
from sous_axe_1_4_extraction import ocr
from sous_axe_1_4_extraction.ocr import LigneOCR, MoteurTesseract, ResultatOCR


def test_thread_limit_is_set_once_and_removed_by_the_last_user():
    os.environ.pop("OMP_THREAD_LIMIT", None)
    entre, peut_sortir = threading.Event(), threading.Event()

    def autre_fil():
        with tesseract.fils_limites():
            entre.set()
            peut_sortir.wait(5)

    fil = threading.Thread(target=autre_fil)
    fil.start()
    entre.wait(5)
    with tesseract.fils_limites():
        assert os.environ["OMP_THREAD_LIMIT"] == "1"
    assert os.environ.get("OMP_THREAD_LIMIT") == "1"  # l'autre fil s'en sert encore
    peut_sortir.set()
    fil.join()
    assert "OMP_THREAD_LIMIT" not in os.environ


def test_an_existing_thread_limit_is_left_alone(monkeypatch):
    monkeypatch.setenv("OMP_THREAD_LIMIT", "4")
    with tesseract.fils_limites():
        assert os.environ["OMP_THREAD_LIMIT"] == "4"
    assert os.environ["OMP_THREAD_LIMIT"] == "4"


def test_tesseract_is_called_with_a_timeout_and_the_same_image_is_read_once(monkeypatch):
    appels = []

    def faux_image_to_data(image, **kwargs):
        appels.append(kwargs)
        return {"text": ["Bonjour"], "conf": ["90"], "block_num": [1], "par_num": [1], "line_num": [1],
                "left": [0], "top": [0], "width": [10], "height": [5]}

    monkeypatch.setattr(ocr.pytesseract, "image_to_data", faux_image_to_data)
    moteur = MoteurTesseract()
    image = np.zeros((20, 20), dtype=np.uint8)
    premier = moteur.reconnaitre(image)
    premier.lignes.append(LigneOCR("modifié", [0, 0, 1, 1], 1.0))  # ne doit pas contaminer le cache
    second = moteur.reconnaitre(image.copy())
    assert len(appels) == 1 and appels[0]["timeout"] == tesseract.DELAI_SECONDES
    assert isinstance(second, ResultatOCR) and [ligne.texte for ligne in second.lignes] == ["Bonjour"]
    moteur.reconnaitre(np.ones((20, 20), dtype=np.uint8))
    assert len(appels) == 2
