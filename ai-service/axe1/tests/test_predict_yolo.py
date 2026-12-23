"""Tests du module de prédiction robuste (sans GPU ni poids réels : modèle factice)."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

DET = Path(__file__).resolve().parents[1] / "sous_axe_1_3_detection" / "yolo"
sys.path.insert(0, str(DET))

from detecteur import (Boite, Detecteur, EntreeInvalide, ModeleInvalide,  # noqa: E402
                       charger_page, charger_seuils, ecrire_empreinte, meilleure_boite_par_classe,
                       verifier_empreinte)

NOMS = {0: "titre", 1: "auteurs", 2: "encadrants", 3: "annee"}


class _T(list):
    def tolist(self):
        return list(self)


class ModeleFactice:
    """Renvoie des boîtes fixes, ou selon l'orientation (largeur > hauteur = page couchée)."""
    names = NOMS

    def __init__(self, boites, couchee_scores_bas=False):
        self.boites, self.couchee = boites, couchee_scores_bas
        self.appels = []

    def predict(self, img, **kw):
        self.appels.append(img.shape)
        bx = self.boites
        if self.couchee and img.shape[1] > img.shape[0]:
            bx = [(xyxy, c, s * 0.1) for xyxy, c, s in bx]
        boxes = SimpleNamespace(xyxy=_T([b[0] for b in bx]), cls=_T([b[1] for b in bx]),
                                conf=_T([b[2] for b in bx]))
        return [SimpleNamespace(boxes=boxes)]


def page_png(tmp_path, nom="p.png", taille=(300, 400), mode="RGB"):
    rng = np.random.default_rng(0)
    arr = rng.integers(0, 255, (taille[1], taille[0], 3), dtype=np.uint8)
    im = Image.fromarray(arr)
    if mode != "RGB":
        im = im.convert(mode)
    p = tmp_path / nom
    im.save(p)
    return p


# ------------------------------------------------------------------ post-traitement

def test_une_boite_par_classe_la_meilleure():
    b = meilleure_boite_par_classe(
        [(10, 10, 110, 60), (12, 12, 100, 50), (5, 300, 50, 320)], [0, 0, 3], [0.4, 0.9, 0.7], 200, 400, {})
    assert [x.label for x in b] == ["titre", "annee"]
    assert b[0].score == 0.9 and b[0].bbox == (12, 12, 88, 38)


def test_boites_bornees_et_degenerees_ignorees():
    b = meilleure_boite_par_classe(
        [(-20, -5, 50, 30), (190, 10, 250, 10.2), (float("nan"), 0, 1, 1)], [1, 2, 0], [0.8, 0.9, 0.9], 200, 100, {})
    assert b == [Boite("auteurs", (0, 0, 50, 30), 0.8)]


def test_seuils_par_classe():
    b = meilleure_boite_par_classe([(0, 0, 10, 10), (0, 20, 10, 30)], [0, 1], [0.3, 0.6], 50, 50,
                                   {"titre": 0.5})
    assert [x.label for x in b] == ["auteurs"]


def test_classe_inconnue_ignoree():
    assert meilleure_boite_par_classe([(0, 0, 10, 10)], [7], [0.9], 50, 50, {}) == []


# ------------------------------------------------------------------ seuils et modèle

def test_seuils_invalides(tmp_path):
    with pytest.raises(ModeleInvalide):
        charger_seuils({"titre": 1.5})
    with pytest.raises(ModeleInvalide):
        charger_seuils({"resume": 0.5})
    (tmp_path / "s.json").write_text("{pas du json")
    with pytest.raises(ModeleInvalide):
        charger_seuils(tmp_path / "s.json")
    assert charger_seuils({"annee": 0.25}) == {"annee": 0.25}


def test_poids_absents_ou_mauvaises_classes(tmp_path):
    with pytest.raises(ModeleInvalide):
        Detecteur(tmp_path / "absent.pt")
    mauvais = ModeleFactice([])
    mauvais.names = {0: "person", 1: "car"}
    with pytest.raises(ModeleInvalide):
        Detecteur(modele=mauvais)


def test_poids_entraines_par_la_chaine_acceptes():
    """Les poids entraînés sur l'export de la chaîne portent THEME, AUTEURS… : même classes, autre orthographe."""
    chaine = ModeleFactice([])
    chaine.names = {0: "THEME", 1: "AUTEURS", 2: "ENCADRANTS", 3: "ANNEE"}
    Detecteur(modele=chaine)
    desordre = ModeleFactice([])
    desordre.names = {0: "AUTEURS", 1: "THEME", 2: "ENCADRANTS", 3: "ANNEE"}
    with pytest.raises(ModeleInvalide):
        Detecteur(modele=desordre)


def test_image_numpy_invalide():
    det = Detecteur(modele=ModeleFactice([]))
    with pytest.raises(EntreeInvalide):
        det.detecter(np.zeros((10, 10), dtype=np.uint8))


def test_modele_recoit_du_bgr():
    m = ModeleFactice([])
    det = Detecteur(modele=m)
    img = np.zeros((100, 80, 3), dtype=np.uint8)
    img[..., 0] = 255  # rouge en RGB
    captured = {}
    orig = m.predict

    def spy(x, **kw):
        captured["px"] = x[0, 0].tolist()
        return orig(x, **kw)
    m.predict = spy
    det.detecter(img)
    assert captured["px"] == [0, 0, 255]


def test_orientation_auto():
    m = ModeleFactice([((10, 10, 50, 30), 0, 0.9)], couchee_scores_bas=True)
    det = Detecteur(modele=m)
    portrait = np.zeros((400, 300, 3), dtype=np.uint8)
    boites, angle = det.detecter_orientation(portrait)
    assert angle in (0, 180) and boites and boites[0].score == pytest.approx(0.9)


# ------------------------------------------------------------------ lecture des entrées

def test_lecture_png_rgba_gris_et_exif(tmp_path):
    for mode in ("RGBA", "L", "P"):
        pg = charger_page(page_png(tmp_path, f"x_{mode}.png", mode=mode))
        assert pg.image.dtype == np.uint8 and pg.image.shape == (400, 300, 3)
    # orientation EXIF 6 (rotation 90°) : la page doit ressortir en portrait
    arr = np.random.default_rng(1).integers(0, 255, (300, 400, 3), dtype=np.uint8)
    im = Image.fromarray(arr)
    exif = im.getexif()
    exif[0x0112] = 6
    p = tmp_path / "photo.jpg"
    im.save(p, exif=exif)
    assert charger_page(p).image.shape[:2] == (400, 300)


@pytest.mark.parametrize("cas", ["absent", "vide", "corrompu", "minuscule", "blanche", "page2"])
def test_entrees_invalides(tmp_path, cas):
    p = tmp_path / "doc.png"
    if cas == "vide":
        p.write_bytes(b"")
    elif cas == "corrompu":
        p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"n'importe quoi" * 10)
    elif cas == "minuscule":
        p = page_png(tmp_path, taille=(20, 20))
    elif cas == "blanche":
        Image.new("RGB", (300, 400), "white").save(p)
    elif cas == "page2":
        p = page_png(tmp_path)
    with pytest.raises(EntreeInvalide):
        charger_page(p, page=2 if cas == "page2" else 1)


def test_pdf(tmp_path):
    pytest.importorskip("pypdfium2")
    arr = np.random.default_rng(2).integers(0, 255, (1100, 850, 3), dtype=np.uint8)
    p = tmp_path / "S001.pdf"
    Image.fromarray(arr).save(p, resolution=100)
    pg = charger_page(p)  # 8,5 x 11 pouces rendu à 200 dpi
    assert pg.nb_pages == 1 and abs(pg.image.shape[1] - 1700) <= 2
    with pytest.raises(EntreeInvalide):
        charger_page(p, page=3)
    (tmp_path / "casse.pdf").write_bytes(b"%PDF-1.4\n garbage")
    with pytest.raises(EntreeInvalide):
        charger_page(tmp_path / "casse.pdf")


# ------------------------------------------------------------------ predict.py de bout en bout

def test_predict_cli_lot_mixte(tmp_path, monkeypatch):
    import detecteur
    import predict
    m = ModeleFactice([((10, 10, 100, 50), 0, 0.9), ((10, 300, 60, 320), 3, 0.2)])
    vrai_init = detecteur.Detecteur.__init__

    def init_factice(self, poids=None, **kw):
        vrai_init(self, modele=m, **kw)
    monkeypatch.setattr(predict.Detecteur, "__init__", init_factice)

    docs = tmp_path / "docs"
    docs.mkdir()
    page_png(docs, "MNM-000001_p1.png")
    page_png(docs, "MNM-000002.jpg")
    (docs / "MNM-000003.png").write_bytes(b"")        # illisible
    page_png(docs, "MNM-000001.jpg")                  # doc_id en double : rejeté, jamais renommé
    page_png(docs, "SANS_ID.png")                     # nom hors contrat : rejeté
    (docs / "notes.txt").write_text("ignoré")
    seuils = tmp_path / "seuils.json"
    seuils.write_text(json.dumps({"annee": 0.5}))
    out = tmp_path / "pred.json"
    code = predict.main(["--weights", "x.pt", "--inputs", str(docs), "--thresholds", str(seuils),
                         "--out", str(out), "--strict"])
    sortie = json.loads(out.read_text())
    rapport = json.loads(out.with_suffix(".rapport.json").read_text())
    assert code == 1
    from commun.contrats import valider
    valider(sortie, "predictions")
    docs_lus = sortie["documents"]
    assert [d["doc_id"] for d in docs_lus] == ["MNM-000001", "MNM-000002"]
    assert all([b["classe"] for b in d["detection"]["boites"]] == ["THEME"] for d in docs_lus)  # annee sous son seuil
    assert all(d["detection"]["methode"] == "yolo" for d in docs_lus)
    assert rapport["documents_en_erreur"] == 3
    erreurs = {e["erreur"].split(" :")[0] for e in rapport["erreurs"]}
    assert {"doc_id en double, fichier ignoré", "nom hors contrat (attendu MNM-XXXXXX)"} <= erreurs
    assert rapport["classes_absentes"]["annee"] == 2


def test_predict_liste_et_eval_au_contrat(tmp_path, monkeypatch):
    """L'ancien format liste reste disponible ; eval_map lit les deux formats."""
    import detecteur
    import eval_map
    import predict
    m = ModeleFactice([((10, 10, 100, 50), 0, 0.9)])
    vrai_init = detecteur.Detecteur.__init__
    monkeypatch.setattr(predict.Detecteur, "__init__", lambda self, poids=None, **kw: vrai_init(self, modele=m, **kw))
    docs = tmp_path / "docs"
    docs.mkdir()
    page_png(docs, "MNM-000001_p1.png")
    ann = tmp_path / "ann.json"
    ann.write_text(json.dumps({"version_contrat": "1.0", "classes": ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"],
                               "repere": "page 1", "annotations": [
        {"doc_id": "MNM-000001", "label": "memoire", "page": 1, "largeur": 300, "hauteur": 400,
         "boites": [{"classe": "THEME", "x0": 10, "y0": 10, "x1": 100, "y1": 50}],
         "champs": {"theme": "t", "auteurs": [], "encadrants": [], "annee": "2020", "resume": ""}}]}))
    for fmt in ("contrat", "liste"):
        out = tmp_path / f"{fmt}.json"
        assert predict.main(["--weights", "x.pt", "--inputs", str(docs), "--out", str(out), "--format", fmt]) == 0
        assert eval_map.evaluate(ann, out, None)["par_classe"]["titre"]["ap"] > 0.99


def test_predict_modele_inutilisable(tmp_path):
    import predict
    assert predict.main(["--weights", str(tmp_path / "absent.pt"), "--inputs", str(tmp_path),
                         "--out", str(tmp_path / "p.json")]) == 2


def test_poids_sans_empreinte_ou_alteres_sont_refuses_avant_chargement(tmp_path, monkeypatch):
    """Un .pt est un pickle : le SHA-256 est contrôlé avant tout appel à YOLO()."""
    poids = tmp_path / "detecteur.pt"
    poids.write_bytes(b"faux poids")
    appels = []
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda chemin: appels.append(chemin)))

    with pytest.raises(ModeleInvalide, match="empreinte SHA-256 absente"):
        Detecteur(poids)

    ecrire_empreinte(poids)
    poids.write_bytes(b"poids remplaces")
    with pytest.raises(ModeleInvalide, match="ne correspond pas"):
        Detecteur(poids)
    assert appels == []   # YOLO() n'a jamais été appelé


def test_empreinte_valide_ou_fournie_est_acceptee(tmp_path):
    poids = tmp_path / "detecteur.pt"
    poids.write_bytes(b"poids sains")
    empreinte = ecrire_empreinte(poids)
    verifier_empreinte(poids)                      # via <poids>.sha256
    verifier_empreinte(poids, empreinte.upper())   # via l'argument, casse indifférente
    poids.with_name(poids.name + ".sha256").unlink()
    poids.with_suffix(".json").write_text(json.dumps({"sha256": empreinte}))
    verifier_empreinte(poids)                      # via le JSON écrit par train_yolo.py
