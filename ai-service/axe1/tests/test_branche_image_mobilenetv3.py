import json

import pytest

pytest.importorskip("torch")
from sous_axe_1_1_corpus.generateurs import couvertures_synthetiques as sc
from sous_axe_1_2_classification import autres_provisoires as po
from sous_axe_1_2_classification import branche_image_mobilenetv3 as ib


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    root = tmp_path_factory.mktemp("d")
    sc.generate(16, 1, root / "mem"); po.generate_others(16, 1, root / "aut")
    return ib.load_rows([root / "mem" / "index.csv", root / "aut" / "index.csv"]), root


@pytest.fixture(scope="module")
def trained(data, tmp_path_factory):
    rows, _ = data
    tr, va = ib.provisional_split(rows, 0.25, seed=3)
    out = tmp_path_factory.mktemp("w")
    cfg = ib.train(tr, va, out, epochs=2, batch_size=8, pretrained=False, device="cpu", log_fn=lambda *_: None)
    return out, cfg, tr, va


def test_metriques():
    m = ib.binary_metrics([1, 1, 0, 0], [0.9, 0.4, 0.6, 0.1], 0.5)
    assert (m["tp"], m["fn"], m["fp"], m["tn"]) == (1, 1, 1, 1) and m["recall"] == 0.5 and m["precision"] == 0.5
    assert ib.auc_score([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]) == 1.0
    assert ib.auc_score([1, 0], [0.5, 0.5]) == 0.5


def test_seuil_garde_le_rappel_cible():
    y = [1] * 10 + [0] * 10
    s = [0.9, 0.8, 0.8, 0.7, 0.7, 0.6, 0.6, 0.5, 0.4, 0.3] + [0.5, 0.4, 0.3, 0.3, 0.2, 0.2, 0.1, 0.1, 0.05, 0.05]
    t, ok = ib.choose_threshold(y, s, 0.9)
    assert ok and ib.binary_metrics(y, s, t)["recall"] >= 0.9


def test_split_provisoire_sans_fuite_et_stratifie(data):
    rows, _ = data
    tr, va = ib.provisional_split(rows, 0.25, seed=1)
    assert not {r["doc_id"] for r in tr} & {r["doc_id"] for r in va}
    assert {r["label"] for r in va} == {"memoire", "autre"}
    assert ib.provisional_split(rows, 0.25, seed=1)[1] == va  # reproductible


def test_le_test_scelle_est_refuse(tmp_path):
    p = tmp_path / "test_sealed.csv"; p.write_text("doc_id\nX\n")
    with pytest.raises(ValueError):
        ib.read_split_ids(p)


def test_audit(data):
    rows, _ = data
    a = ib.audit_rows(rows)
    assert not a["illisibles"] and a["par_classe"] == {"autre": 16, "memoire": 16}


def test_entrainement_produit_poids_config_courbes(trained):
    out, cfg, tr, va = trained
    for f in ("mobilenetv3_cnn.pt", "config.json", "curves.csv", "scores_val.csv"):
        assert (out / f).exists()
    c = json.loads((out / "config.json").read_text(encoding="utf-8"))
    for k in ("img_size", "mean", "std", "classes", "seed", "torch", "date", "threshold_val", "best_epoch"):
        assert k in c
    assert c["classes"] == ["autre", "memoire"] and c["test_scelle_utilise"] is False
    assert c["n_train"] == len(tr) and c["n_val"] == len(va)


def test_image_predict_cpu_entre_0_et_1(trained, data):
    out, *_ = trained
    rows, _ = data
    s = ib.image_predict(rows[0]["path"], out)
    assert isinstance(s, float) and 0.0 <= s <= 1.0
    assert ib.image_predict(rows[0]["path"], out) == pytest.approx(s)  # déterministe


def test_image_corrompue_ne_plante_pas_le_lot(trained, data, tmp_path):
    out, *_ = trained
    rows, _ = data
    bad = tmp_path / "corrompue.png"; bad.write_bytes(b"ceci n'est pas une image")
    vide = tmp_path / "vide.png"; vide.write_bytes(b"")
    paths = [rows[0]["path"], str(bad), rows[1]["path"], str(vide), str(tmp_path / "absente.png"), rows[2]["path"]]
    res = ib.predict_batch(paths, out, batch_size=4)
    assert [r is None for r in res] == [False, True, False, True, True, False]
    assert all(0.0 <= r <= 1.0 for r in res if r is not None)
    assert ib.image_predict(bad, out) is None


def test_predict_dataset_ecrit_un_score_par_doc_id(trained, data, tmp_path):
    out, *_ = trained
    rows, _ = data
    f = tmp_path / "scores.csv"
    ib.predict_dataset(rows[:5], f, out)
    lines = f.read_text(encoding="utf-8").strip().split("\n")
    assert lines[0] == "doc_id,score_cnn" and len(lines) == 6 and lines[1].startswith(rows[0]["doc_id"])


def test_backbone_gele_et_une_seule_sortie():
    m = ib.build_model(pretrained=False)
    assert m.classifier[3].out_features == 1
    assert [n for n, p in m.named_parameters() if p.requires_grad] == ["classifier.3.weight", "classifier.3.bias"]
    assert any(p.requires_grad for p in ib.build_model(False, unfreeze_last=2).features[-1].parameters())


def test_le_modele_qui_dit_memoire_a_tout_n_est_pas_choisi():
    tout_memoire = ib.selection_key({"recall": 1.0, "precision": 0.5}, 0.69)
    vrai_modele = ib.selection_key({"recall": 0.93, "precision": 0.96}, 0.2)
    assert vrai_modele > tout_memoire
    assert ib.selection_key({"recall": 0.95, "precision": 0.9}, 0.3) > vrai_modele


def test_lecture_des_splits_txt_et_csv(tmp_path):
    (tmp_path / "train.txt").write_text("A1\nA2\n\n# commentaire\nA3\n", encoding="utf-8")
    (tmp_path / "validation.txt").write_text("doc_id\nB1\n", encoding="utf-8")
    (tmp_path / "val.csv").write_text("doc_id,label\nC1,memoire\nC2,autre\n", encoding="utf-8")
    assert ib.read_split_ids(tmp_path / "train.txt") == {"A1", "A2", "A3"}
    assert ib.read_split_ids(tmp_path / "validation.txt") == {"B1"}
    assert ib.read_split_ids(tmp_path / "val.csv") == {"C1", "C2"}
    (tmp_path / "test.txt").write_text("Z1\n")
    with pytest.raises(ValueError):
        ib.read_split_ids(tmp_path / "test.txt")
