from PIL import Image

from sous_axe_1_1_corpus.generateurs import couvertures_synthetiques as sc


def test_generation_et_controle(tmp_path):
    assert sc.generate(15, 42, tmp_path) == 15
    assert sc.check(tmp_path) == []


def test_format_normalise(tmp_path):
    sc.generate(5, 1, tmp_path)
    for p in (tmp_path / "images").glob("*.png"):
        with Image.open(p) as im:
            assert im.size == (1240, 1754) and im.mode == "RGB"


def test_reproductible(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    sc.generate(3, 7, a); sc.generate(3, 7, b)
    assert (a / "labels/MNM-210002.txt").read_text() == (b / "labels/MNM-210002.txt").read_text()


def test_quatre_zones_sans_chevauchement_themes_longs(tmp_path):
    sc.generate(60, 3, tmp_path)
    assert not [e for e in sc.check(tmp_path) if "chevauchement" in e]


def test_controle_detecte_les_erreurs(tmp_path):
    sc.generate(2, 1, tmp_path)
    (tmp_path / "images/MNM-210001.png").unlink()
    assert any("manquant" in e for e in sc.check(tmp_path))
    sc.generate(2, 1, tmp_path)
    (tmp_path / "labels/MNM-210002.txt").write_text("0 0.5 0.5 0.2 0.2\n1 0.5 0.5 0.2 0.2\n2 0.9 0.9 0.5 0.5\n3 0.1 0.1 0.1 0.1\n")
    assert any("chevauchement" in e or "hors page" in e for e in sc.check(tmp_path))


def test_provenance_synthetique(tmp_path):
    sc.generate(3, 1, tmp_path)
    assert "synthetic" in (tmp_path / "index.csv").read_text()


def test_lot_donne_la_plage(tmp_path):
    sc.generate(2, 1, tmp_path, lot=12)
    assert (tmp_path / "images/MNM-212001.png").exists()
    assert sc.check(tmp_path) == []


def test_identifiant_hors_contrat_signale(tmp_path):
    sc.generate(1, 1, tmp_path)
    index = tmp_path / "index.csv"
    index.write_text(index.read_text(encoding="utf-8").replace("MNM-210001,", "SYN-MEM-0001,", 1), encoding="utf-8")
    assert any("hors contrat" in e for e in sc.check(tmp_path))


def test_mode_label_plus_large_que_value(tmp_path):
    a, b = tmp_path / "v", tmp_path / "l"
    sc.generate(3, 5, a, box_mode="value"); sc.generate(3, 5, b, box_mode="label")
    assert sc.check(b) == []
    for i in (1, 2, 3):
        va = (a / f"labels/MNM-21000{i}.txt").read_text().split("\n")[1].split()
        lb = (b / f"labels/MNM-21000{i}.txt").read_text().split("\n")[1].split()
        assert float(lb[4]) > float(va[4])  # hauteur plus grande avec l'étiquette


def test_style_enspd_deux_colonnes(tmp_path):
    sc.generate(40, 11, tmp_path, style="enspd")
    assert sc.check(tmp_path) == []
    assert "enspd" in (tmp_path / "index.csv").read_text(encoding="utf-8")


def test_style_enspd_boites_dans_le_cadre(tmp_path):
    import json
    sc.generate(60, 5, tmp_path, style="enspd")
    for p in (tmp_path / "fields").glob("*.json"):
        for z in json.loads(p.read_text(encoding="utf-8"))["fields"].values():
            assert z["box_px"][3] <= sc.H - 62 and z["box_px"][2] <= sc.W - 62


def test_style_mixte_contient_les_deux(tmp_path):
    sc.generate(40, 2, tmp_path)
    txt = (tmp_path / "index.csv").read_text(encoding="utf-8")
    assert "enspd" in txt and "classique" in txt
