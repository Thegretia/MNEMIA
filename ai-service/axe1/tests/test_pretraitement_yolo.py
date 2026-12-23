"""Tests du prétraitement photométrique pour YOLOv8n (sous-axe 1.3) : pytest tests/test_pretraitement_yolo.py"""

import cv2
import numpy as np
import pytest
import yaml

from sous_axe_1_3_detection.pretraitement_yolo import VARIANTES, appliquer, deriver_jeu_yolo


def _page(hauteur=320, largeur=224, seed=0):
    """Fausse page : fond clair dégradé (ombre), trois lignes de « texte » sombres, un peu de bruit."""
    rng = np.random.default_rng(seed)
    degrade = np.linspace(235, 150, largeur, dtype=np.float32)[None, :].repeat(hauteur, axis=0)
    page = np.stack([degrade] * 3, axis=-1)
    for y in (40, 90, 140):
        page[y : y + 12, 30:190] = 30
    page += rng.normal(0, 3, page.shape)
    return np.clip(page, 0, 255).astype(np.uint8)


@pytest.mark.parametrize("nom", list(VARIANTES))
def test_taille_type_et_determinisme(nom):
    page = _page()
    a, b = appliquer(page, nom), appliquer(page, nom)
    assert a.shape == page.shape and a.dtype == np.uint8
    assert np.array_equal(a, b)


@pytest.mark.parametrize("nom", list(VARIANTES))
def test_entree_non_modifiee(nom):
    page = _page()
    copie = page.copy()
    appliquer(page, nom)
    assert np.array_equal(page, copie)


def test_reference_inchangee():
    page = _page()
    assert np.array_equal(appliquer(page, "aucun"), page)


@pytest.mark.parametrize("nom", [n for n in VARIANTES if n != "aucun"])
def test_trois_canaux_identiques(nom):
    sortie = appliquer(_page(), nom)
    assert np.array_equal(sortie[..., 0], sortie[..., 1]) and np.array_equal(sortie[..., 1], sortie[..., 2])


def test_autocontraste_etire_la_plage():
    faible = np.full((100, 100, 3), 120, np.uint8)
    faible[40:60, 20:80] = 100
    sortie = appliquer(faible, "gris_autocontraste")
    assert int(sortie.max()) - int(sortie.min()) > int(faible.max()) - int(faible.min())


def test_page_unie_ne_plante_pas():
    unie = np.full((64, 64, 3), 200, np.uint8)
    for nom in VARIANTES:
        assert appliquer(unie, nom).shape == unie.shape


def test_fond_reduit_la_derive_de_lumiere():
    page = _page()
    avant = float(np.std([page[200:300, :56, 0].mean(), page[200:300, -56:, 0].mean()]))
    sortie = appliquer(page, "fond")
    apres = float(np.std([sortie[200:300, :56, 0].mean(), sortie[200:300, -56:, 0].mean()]))
    assert apres < avant


def test_otsu_est_binaire():
    assert set(np.unique(appliquer(_page(), "otsu"))) <= {0, 255}


def test_variante_inconnue_et_mauvaise_entree():
    with pytest.raises(ValueError):
        appliquer(_page(), "inconnue")
    with pytest.raises(ValueError):
        appliquer(np.zeros((10, 10), np.uint8), "clahe")
    with pytest.raises(ValueError):
        appliquer(_page().astype(np.float32), "clahe")


def _jeu_yolo(racine, avec_test=False):
    for jeu in ("train", "val") + (("test",) if avec_test else ()):
        (racine / "images" / jeu).mkdir(parents=True)
        (racine / "labels" / jeu).mkdir(parents=True)
    for jeu, doc in (("train", "MNM-000001"), ("val", "MNM-000002")):
        cv2.imwrite(str(racine / "images" / jeu / f"{doc}.png"), cv2.cvtColor(_page(), cv2.COLOR_RGB2BGR))
        (racine / "labels" / jeu / f"{doc}.txt").write_text("0 0.5 0.2 0.6 0.1\n3 0.5 0.9 0.2 0.05\n", encoding="utf-8")
    (racine / "data.yaml").write_text(
        yaml.safe_dump(
            {
                "path": str(racine),
                "train": "images/train",
                "val": "images/val",
                "names": {0: "titre", 1: "auteurs", 2: "encadrants", 3: "annee"},
            }
        ),
        encoding="utf-8",
    )


def test_jeu_derive_garde_etiquettes_et_taille(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    _jeu_yolo(src)
    bilan = deriver_jeu_yolo(src, "clahe", dst)
    assert bilan["images"] == {"train": 1, "val": 1} and not bilan["illisibles"]
    for jeu, doc in (("train", "MNM-000001"), ("val", "MNM-000002")):
        assert (dst / "labels" / jeu / f"{doc}.txt").read_text() == (src / "labels" / jeu / f"{doc}.txt").read_text()
        ecrite = cv2.imread(str(dst / "images" / jeu / f"{doc}.png"))
        assert ecrite is not None and ecrite.shape == _page().shape
    cfg = yaml.safe_load((dst / "data.yaml").read_text(encoding="utf-8"))
    assert cfg["path"] == str(dst.resolve()) and "test" not in cfg and cfg["names"][3] == "annee"


def test_le_jeu_test_n_est_jamais_traite(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    _jeu_yolo(src, avec_test=True)
    cv2.imwrite(str(src / "images" / "test" / "MNM-000003.png"), cv2.cvtColor(_page(), cv2.COLOR_RGB2BGR))
    with pytest.raises(ValueError, match="test scellé"):
        deriver_jeu_yolo(src, "clahe", dst, jeux=("train", "val", "test"))
    deriver_jeu_yolo(src, "clahe", dst)
    assert not (dst / "images" / "test").exists()


def test_refuse_d_ecraser_la_source(tmp_path):
    _jeu_yolo(tmp_path / "src")
    with pytest.raises(ValueError):
        deriver_jeu_yolo(tmp_path / "src", "clahe", tmp_path / "src")


def test_image_illisible_signalee_sans_arreter(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    _jeu_yolo(src)
    (src / "images" / "train" / "MNM-000009.png").write_bytes(b"pas une image")
    bilan = deriver_jeu_yolo(src, "fond", dst)
    assert bilan["illisibles"] == ["train/MNM-000009.png"] and bilan["images"]["train"] == 1
