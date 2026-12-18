"""predictions.json (détection) : assemblage, conformité au schéma, doc_id / boîtes / confiance."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

AXE1 = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "predictions_detection",
    AXE1 / "sous_axe_1_3_detection" / "predictions_detection.py",
)
pd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pd)

CHEMIN_FIXTURE = Path(__file__).parent / "fixtures" / "predictions" / "predictions_detection_valide.json"
SCHEMA = json.loads((AXE1 / "contrats" / "predictions.schema.json").read_text(encoding="utf-8"))
VALIDE = json.loads(CHEMIN_FIXTURE.read_text(encoding="utf-8"))
MOTIF = pd.motif_doc_id(SCHEMA)
W, H = 1654, 2339
SHA = {
    i: f"{h}{str(i) * (64 - 16)}"
    for i, h in (
        (1, "0cf67b5997241a83"),
        (2, "161a02998f5d189c"),
        (3, "632c9c641cb68e6e"),
        (4, "a9963de84ce90f53"),
    )
}


def _docs(avec_split=False):
    docs = []
    for i, label in ((1, "memoire"), (2, "autre"), (3, "memoire"), (4, "memoire")):
        docs.append(
            {
                "doc_id": f"MNM-00000{i}",
                "sha256": SHA[i],
                "label": label,
                "nb_pages": 2 if i == 1 else 1,
                "pages": [
                    {
                        "page": p,
                        "image": f"images/MNM-00000{i}_p{p}.png",
                        "largeur": W,
                        "hauteur": H,
                        "sha256": "x",
                    }
                    for p in range(1, (2 if i == 1 else 1) + 1)
                ],
            }
        )
    if avec_split:
        for d, s in zip(docs, ["validation", "validation", "validation", "train"], strict=False):
            d["split"] = s
    return docs


def _ecrire(tmp_path, data, nom="p.json"):
    f = tmp_path / nom
    f.write_text(json.dumps(data), encoding="utf-8")
    return f


def _valider(tmp_path, data):
    rap = pd.Rapport()
    pd.valider_fichier(_ecrire(tmp_path, data), SCHEMA, rap)
    return rap


def _m(fn):
    def appliquer(d):
        d = copy.deepcopy(d)
        fn(d)
        return d

    return appliquer


def _apparier(data, docs, **kw):
    rap = pd.Rapport()
    pd.verifier_appariement("p.json", data, docs, rap, motif=MOTIF, **kw)
    return rap


# ------------------------------------------------------------------ schéma + règles
def test_fixture_valide(tmp_path):
    rap = _valider(tmp_path, VALIDE)
    assert rap.ok, rap.erreurs
    assert not rap.avertissements, rap.avertissements
    assert rap.stats["detection"]["boites"] == 5
    assert rap.stats["detection"]["confiance"]["min"] == 0.52


@pytest.mark.parametrize(
    "mutation",
    [
        _m(lambda d: d.update(version_contrat="2.0")),
        _m(lambda d: d["documents"][0].update(doc_id="DOC-0cf67b5997241a83")),
        _m(lambda d: d["documents"][0].update(doc_id="S04_M_2019_012")),
        _m(lambda d: d["documents"][0]["detection"].pop("page")),
        _m(lambda d: d["documents"][0]["detection"].pop("boites")),
        _m(lambda d: d["documents"][0]["detection"].update(page="1")),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(classe="titre")),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].pop("x1")),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(x0=-3)),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(confiance=1.2)),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(confiance=-0.1)),
        # règles hors schéma, classées en erreur
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].pop("confiance")),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(x1=100)),
        _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(y1=975)),
        _m(lambda d: d["documents"][0].pop("detection")),
        _m(
            lambda d: d["documents"][0].update(
                classification={
                    "score_fusion": 0.9,
                    "label_predit": "memoire",
                    "seuil": 0.5,
                    "modalites": ["image"],
                }
            )
        ),
    ],
)
def test_cas_invalides(tmp_path, mutation):
    assert not _valider(tmp_path, mutation(VALIDE)).ok


def test_confiance_absente_message(tmp_path):
    rap = _valider(tmp_path, _m(lambda d: d["documents"][0]["detection"]["boites"][0].pop("confiance"))(VALIDE))
    assert any("sans `confiance`" in e for e in rap.erreurs)


@pytest.mark.parametrize(
    "mutation, extrait",
    [
        (
            _m(lambda d: d["documents"][0]["detection"]["boites"].append(dict(d["documents"][0]["detection"]["boites"][0]))),
            "plusieurs boîtes pour une même classe",
        ),
        (_m(lambda d: d["documents"][0]["detection"]["boites"][0].update(x0=305.5)), "non entières"),
        (_m(lambda d: d["documents"][0]["detection"]["boites"][0].update(confiance=0.95123)), "4 décimales"),
        (_m(lambda d: d["documents"][0]["detection"].update(methode="heuristique")), "hors du vocabulaire"),
        (_m(lambda d: d.update(modeles={})), "modeles est vide"),
    ],
)
def test_avertissements(tmp_path, mutation, extrait):
    rap = _valider(tmp_path, mutation(VALIDE))
    assert rap.ok, rap.erreurs
    assert any(extrait in a for a in rap.avertissements), rap.avertissements


def test_page_sans_boite_acceptee(tmp_path):
    assert _valider(tmp_path, _m(lambda d: d["documents"][1]["detection"].update(boites=[]))(VALIDE)).ok


# ------------------------------------------------------------------ appariement
def test_appariement_complet():
    rap = _apparier(VALIDE, _docs(), ids_attendus={"MNM-000001", "MNM-000002", "MNM-000003"})
    assert rap.ok, rap.erreurs
    assert rap.stats["memoires_attendus"] == rap.stats["memoires_couverts"] == 2  # MNM-000002 est « autre »


def test_memoire_sans_detection_en_erreur_si_jeu_attendu():
    rap = _apparier(VALIDE, _docs(), ids_attendus={"MNM-000001", "MNM-000003", "MNM-000004"})
    assert any("sans détection" in e and "MNM-000004" in e for e in rap.erreurs)


def test_sans_jeu_attendu_avertissement_seulement():
    rap = _apparier(VALIDE, _docs())
    assert rap.ok and any("MNM-000004" in w for w in rap.avertissements)


def test_split_si_documents_le_portent():
    rap = _apparier(VALIDE, _docs(avec_split=True), split="val")
    assert rap.ok, rap.erreurs


def test_split_absent_de_documents_json():
    assert any("n'a pas de champ `split`" in w for w in _apparier(VALIDE, _docs(), split="val").avertissements)


def test_orpheline_doc_hash_via_sha256():
    d = _m(lambda d: d["documents"][0].update(doc_id="DOC-0cf67b5997241a83"))(VALIDE)
    msg = next(e for e in _apparier(d, _docs()).erreurs if "absents de documents.json" in e)
    assert "DOC-0cf67b5997241a83 = MNM-000001 (via sha256)" in msg


def test_doublon_doc_page():
    d = copy.deepcopy(VALIDE)
    d["documents"].append(copy.deepcopy(d["documents"][0]))
    assert any("en double pour MNM-000001, page 1" in e for e in _apparier(d, _docs()).erreurs)


def test_meme_document_deux_pages_accepte():
    d = copy.deepcopy(VALIDE)
    p2 = copy.deepcopy(d["documents"][0])
    p2["detection"]["page"] = 2
    d["documents"].append(p2)
    assert _apparier(d, _docs()).ok


def test_page_hors_plage():
    d = _m(lambda d: d["documents"][1]["detection"].update(page=2))(VALIDE)  # MNM-000003 n'a qu'une page
    assert any("hors de 1..1" in e for e in _apparier(d, _docs()).erreurs)


def test_boite_hors_page_et_tolerance():
    d = _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(x1=W + 5))(VALIDE)
    assert any("dépasse la page" in e for e in _apparier(d, _docs()).erreurs)
    d2 = _m(lambda d: d["documents"][0]["detection"]["boites"][0].update(x1=W + 1))(VALIDE)
    assert _apparier(d2, _docs()).ok
    assert not _apparier(d2, _docs(), tolerance=0).ok


# ------------------------------------------------------------------ assemblage
def test_assembler_json_fusionne_et_trie():
    a = _ecrire(
        Path(pytest.importorskip("tempfile").mkdtemp()),
        {
            "version_contrat": "1.0",
            "modeles": {"detection": "v1"},
            "jeu": "validation",
            "documents": [VALIDE["documents"][1]],
        },
        "a.json",
    )
    b = _ecrire(
        a.parent,
        {
            "version_contrat": "1.0",
            "modeles": {"detection": "v1"},
            "jeu": "validation",
            "documents": [VALIDE["documents"][0]],
        },
        "b.json",
    )
    rap = pd.Rapport()
    modeles, jeu, entrees = pd.assembler_depuis_json([a, b], rap)
    assert rap.ok and jeu == "validation" and modeles == {"detection": "v1"}
    assert [e["doc_id"] for e in entrees] == ["MNM-000001", "MNM-000003"]


def test_assembler_json_conflits(tmp_path):
    a = _ecrire(
        tmp_path,
        {
            "version_contrat": "1.0",
            "modeles": {"detection": "v1"},
            "jeu": "validation",
            "documents": [VALIDE["documents"][0]],
        },
        "a.json",
    )
    b = _ecrire(
        tmp_path,
        {
            "version_contrat": "1.0",
            "modeles": {"detection": "v2"},
            "jeu": "test",
            "documents": [VALIDE["documents"][0]],
        },
        "b.json",
    )
    rap = pd.Rapport()
    pd.assembler_depuis_json([a, b], rap)
    assert any("en double" in e for e in rap.erreurs)
    assert any("modeles.detection diffère" in e for e in rap.erreurs)
    assert any("`jeu` différent" in e for e in rap.erreurs)


# ------------------------------------------------------------------ CLI
def test_cli_valider(tmp_path):
    docs = _ecrire(tmp_path, {"version_contrat": "1.0", "documents": _docs()}, "documents.json")
    ids = tmp_path / "ids.txt"
    ids.write_text("MNM-000001\nMNM-000002\nMNM-000003\n", encoding="utf-8")
    rapport = tmp_path / "r.json"
    base = ["valider", "--predictions", str(CHEMIN_FIXTURE), "--documents", str(docs), "--ids-attendus", str(ids)]
    assert pd.main([*base, "--rapport-json", str(rapport)]) == 0
    assert json.loads(rapport.read_text(encoding="utf-8"))["ok"] is True
    ko = _m(lambda d: d["documents"][0].update(doc_id="MNM-999999"))(VALIDE)
    assert (
        pd.main(
            [
                "valider",
                "--predictions",
                str(_ecrire(tmp_path, ko, "ko.json")),
                "--documents",
                str(docs),
                "--ids-attendus",
                str(ids),
            ]
        )
        == 1
    )


BRUT = json.loads((Path(__file__).parent / "fixtures" / "predictions" / "resultats_detection_brut.json").read_text(encoding="utf-8"))


def _docs_reels():
    """Pages 1240×1754 : taille des images réellement détectées (max x1 observé : 1241)."""
    return [
        {
            "doc_id": i,
            "label": "memoire",
            "nb_pages": 1,
            "pages": [{"page": 1, "image": f"{i}_p1.png", "largeur": 1240, "hauteur": 1754, "sha256": "x"}],
        }
        for i in BRUT
    ]


def test_convertir_resultats_fidele_par_defaut():
    rap = pd.Rapport()
    entrees = pd.convertir_resultats(BRUT, 1, "yolo", False, False, rap)
    assert rap.ok and [e["doc_id"] for e in entrees] == ["MNM-000001", "MNM-000004"]
    assert entrees[0]["detection"]["page"] == 1 and entrees[0]["detection"]["methode"] == "yolo"
    assert entrees[0]["detection"]["boites"] == BRUT["MNM-000001"]  # rien supprimé ni arrondi


def test_convertir_resultats_une_par_classe_et_arrondi():
    rap = pd.Rapport()
    boites = pd.convertir_resultats(BRUT, 1, "yolo", True, True, rap)[0]["detection"]["boites"]
    assert sorted(b["classe"] for b in boites) == ["ANNEE", "AUTEURS", "ENCADRANTS", "THEME"]
    assert [b["confiance"] for b in boites] == sorted((b["confiance"] for b in boites), reverse=True)
    assert all(isinstance(b[k], int) for b in boites for k in ("x0", "y0", "x1", "y1"))
    theme = next(b for b in boites if b["classe"] == "THEME")
    assert theme == {"classe": "THEME", "x0": 125, "y0": 461, "x1": 989, "y1": 560, "confiance": 0.8989}


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"MNM-000001": "x"},
        {"MNM-000001": [{"classe": "THEME", "x0": 1, "y0": 1, "x1": 2, "y1": 2}]},
        {"MNM-000001": [{"classe": "THEME", "x0": "1", "y0": 1, "x1": 2, "y1": 2, "confiance": 0.5}]},
    ],
)
def test_convertir_resultats_erreurs(data):
    rap = pd.Rapport()
    pd.convertir_resultats(data, 1, "yolo", False, False, rap)
    assert not rap.ok


PREDICT = [
    {
        "doc_id": "MNM-000001",
        "boites": [
            {"label": "titre", "bbox": [100, 200, 300, 50], "score": 0.9},
            {"label": "annee", "bbox": [10, 20, 30, 40], "score": 0.7},
        ],
        "methode_detection": "yolo",
        "versions": {"detecteur": "v0.2"},
    },
    {"doc_id": "MNM-000004", "boites": [], "methode_detection": "repli", "versions": {"detecteur": "v0.2"}},
]


def test_convertir_predict_format_cdc():
    rap = pd.Rapport()
    modeles, entrees = pd.convertir_predict(PREDICT, 1, False, False, rap)
    assert rap.ok and modeles == {"detection": "v0.2"}
    assert entrees[0]["detection"]["boites"][0] == {"classe": "THEME", "x0": 100, "y0": 200, "x1": 400, "y1": 250, "confiance": 0.9}
    assert entrees[1]["detection"]["methode"] == "repli" and entrees[1]["detection"]["boites"] == []


def test_convertir_predict_erreurs():
    mauvais = copy.deepcopy(PREDICT)
    mauvais[0]["boites"][0]["label"] = "logo"
    mauvais[0]["boites"][1]["bbox"] = [1, 2, 3]
    rap = pd.Rapport()
    pd.convertir_predict(mauvais, 1, False, False, rap)
    assert len(rap.erreurs) == 2
    assert not pd.convertir_predict({"a": 1}, 1, False, False, pd.Rapport())[1]


def _cli_assembler(tmp_path, source, extra=()):
    docs = _ecrire(tmp_path, {"version_contrat": "1.0", "documents": _docs_reels()}, "documents.json")
    ids = tmp_path / "ids.txt"
    ids.write_text("\n".join(BRUT) + "\n", encoding="utf-8")
    sortie = tmp_path / "predictions_detection.json"
    rapport = tmp_path / "rapport.json"
    code = pd.main(
        [
            "assembler",
            *source,
            "--documents",
            str(docs),
            "--ids-attendus",
            str(ids),
            "--sortie",
            str(sortie),
            "--jeu",
            "validation",
            "--modele",
            "detection=yolov8n_graine_11",
            "--rapport-json",
            str(rapport),
            *extra,
        ]
    )
    return code, sortie, json.loads(rapport.read_text(encoding="utf-8"))


def test_cli_assembler_resultats_reels(tmp_path):
    brut = _ecrire(tmp_path, BRUT, "brut.json")
    code, sortie, rap = _cli_assembler(tmp_path, ["--resultats", str(brut)])
    assert code == 0, rap["erreurs"]
    ecrit = json.loads(sortie.read_text(encoding="utf-8"))
    assert ecrit["version_contrat"] == "1.0" and ecrit["jeu"] == "validation" and ecrit["modeles"] == {"detection": "yolov8n_graine_11"}
    assert any("plusieurs boîtes pour une même classe" in a for a in rap["avertissements"])
    assert rap["stats"]["detection"]["boites"] == sum(len(v) for v in BRUT.values())


def test_cli_assembler_une_par_classe_et_arrondi_sans_avertissement(tmp_path):
    brut = _ecrire(tmp_path, BRUT, "brut.json")
    code, _, rap = _cli_assembler(tmp_path, ["--resultats", str(brut)], ["--une-par-classe", "--arrondir"])
    assert code == 0 and not rap["avertissements"], rap["avertissements"]


def test_cli_assembler_predict_json(tmp_path):
    f = _ecrire(tmp_path, PREDICT, "predict.json")
    code, sortie, rap = _cli_assembler(tmp_path, ["--predict-json", str(f)])
    assert code == 0, rap["erreurs"]
    assert json.loads(sortie.read_text(encoding="utf-8"))["modeles"] == {"detection": "yolov8n_graine_11"}


def test_cli_assembler_n_ecrit_rien_en_cas_d_erreur(tmp_path):
    mauvais = copy.deepcopy(PREDICT)
    mauvais[0]["boites"][0]["label"] = "logo"
    code, sortie, _ = _cli_assembler(tmp_path, ["--predict-json", str(_ecrire(tmp_path, mauvais, "p.json"))])
    assert code == 1 and not sortie.exists()


def test_cli_assembler_detecte_les_ids_orphelins(tmp_path):
    brut = _ecrire(tmp_path, {"DOC-0cf67b5997241a83": BRUT["MNM-000001"]}, "brut.json")
    code, sortie, rap = _cli_assembler(tmp_path, ["--resultats", str(brut)])
    assert code == 1 and sortie.exists()
    assert any("[schéma]" in e for e in rap["erreurs"])
