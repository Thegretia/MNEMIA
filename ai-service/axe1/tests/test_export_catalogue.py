"""extraction.json : assemblage, validation ; catalogue.csv : une ligne par doc_id, UTF-8, RFC 4180."""

import copy
import csv
import io
import json
from pathlib import Path

import pytest

from sous_axe_1_4_extraction import export_catalogue as ec

AXE1 = Path(__file__).resolve().parents[1]

CHEMIN_FIXTURE = Path(__file__).parent / "fixtures" / "extraction" / "extraction_valide.json"
SCHEMA = json.loads((AXE1 / "contrats" / "extraction.schema.json").read_text(encoding="utf-8"))
VALIDE = json.loads(CHEMIN_FIXTURE.read_text(encoding="utf-8"))
COLONNES = ["doc_id", "filename", "theme", "auteurs", "encadrants", "annee", "resume", "type_pdf", "source_extraction"]
SHA = {1: "0cf67b5997241a83" + "0" * 48, 2: "161a02998f5d189c" + "1" * 48, 3: "632c9c641cb68e6e" + "2" * 48}


def _docs():
    return [
        {"doc_id": "MNM-000001", "fichier": "pdf/memoire_001.pdf", "sha256": SHA[1], "label": "memoire", "type_pdf": "scan", "nb_pages": 5},
        {
            "doc_id": "MNM-000002",
            "fichier": "pdf/memoire_002.pdf",
            "sha256": SHA[2],
            "label": "memoire",
            "type_pdf": "numerique",
            "nb_pages": 3,
        },
        {"doc_id": "MNM-000003", "fichier": "pdf/memoire_003.pdf", "sha256": SHA[3], "label": "memoire", "type_pdf": "scan", "nb_pages": 2},
        {
            "doc_id": "MNM-000004",
            "fichier": "pdf/memoire_004.pdf",
            "sha256": "f" * 64,
            "label": "autre",
            "type_pdf": "numerique",
            "nb_pages": 1,
        },
    ]


def _ecrire(tmp_path, data, nom="e.json"):
    f = tmp_path / nom
    f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return f


def _m(fn):
    def appliquer(d):
        d = copy.deepcopy(d)
        fn(d)
        return d

    return appliquer


def _valider(tmp_path, data):
    rap = ec.Rapport()
    ec.valider_extraction(_ecrire(tmp_path, data), SCHEMA, rap)
    return rap


def _lire_csv(chemin):
    texte = Path(chemin).read_bytes().decode("utf-8-sig")
    return list(csv.reader(io.StringIO(texte, newline="")))


# ------------------------------------------------------------------ validation d'extraction.json
def test_fixture_valide(tmp_path):
    rap = _valider(tmp_path, VALIDE)
    assert rap.ok, rap.erreurs
    assert not rap.avertissements, rap.avertissements
    assert rap.stats["extraction"]["sources"] == {"ocr_tesseract": 1, "natif": 1, "ocr_easyocr": 1}


@pytest.mark.parametrize(
    "mutation",
    [
        _m(lambda d: d.pop("version_contrat")),
        _m(lambda d: d.update(version_contrat="2.0")),
        _m(lambda d: d.pop("documents")),
        _m(lambda d: d["documents"][0].update(doc_id="DOC-0cf67b5997241a83")),
        _m(lambda d: d["documents"][0].update(source="ocr_inconnu")),
        _m(lambda d: d["documents"][0].pop("nb_pages")),
        _m(lambda d: d["documents"][0]["champs"].pop("theme")),
        _m(lambda d: d["documents"][0]["champs"]["theme"].pop("brut")),
        # règles hors schéma, classées en erreur
        _m(lambda d: d["documents"][0]["champs"]["theme"].update(confiance=1.4)),
        _m(lambda d: d["documents"][0]["champs"]["auteurs"].update(valeur="PÉTÉYÉ Ance")),
        _m(lambda d: d["documents"][0]["champs"]["theme"].update(valeur=["a", "b"])),
        _m(lambda d: d["documents"][0]["champs"]["auteurs"].update(valeur=["ok", 3])),
        _m(lambda d: d["documents"][0].update(nb_pages=0)),
        _m(lambda d: d["documents"][0].update(temps_cpu_s=-1)),
        _m(lambda d: d["documents"].append(copy.deepcopy(d["documents"][0]))),
    ],
)
def test_cas_invalides(tmp_path, mutation):
    assert not _valider(tmp_path, mutation(VALIDE)).ok


@pytest.mark.parametrize(
    "mutation, extrait",
    [
        (_m(lambda d: d["documents"][0]["champs"]["theme"].update(valeur="Deux\nlignes")), "retour à la ligne"),
        (_m(lambda d: d["documents"][0]["champs"]["theme"].update(valeur=" espace  double ")), "retour à la ligne"),
        (_m(lambda d: d["documents"][0]["champs"]["annee"].update(valeur="vers 2019")), "pas 4 chiffres"),
        (_m(lambda d: d["documents"][0]["champs"]["auteurs"].update(valeur=["DUPONT ; MARTIN"])), "séparateur du catalogue"),
    ],
)
def test_avertissements(tmp_path, mutation, extrait):
    rap = _valider(tmp_path, mutation(VALIDE))
    assert rap.ok, rap.erreurs
    assert any(extrait in a for a in rap.avertissements), rap.avertissements


def test_champs_supplementaires_et_cles_en_plus_toleres(tmp_path):
    d = _m(lambda d: d["documents"][0]["champs"].update(titre_alt={"valeur": "x", "brut": "x", "confiance": None}))(VALIDE)
    assert _valider(tmp_path, d).ok  # temps_ecoule_s est déjà présent dans la fixture, comme dans le vrai fichier


# ------------------------------------------------------------------ appariement
def _apparier(data, docs, **kw):
    rap = ec.Rapport()
    ec.verifier_appariement("e.json", data, docs, rap, motif=ec.motif_doc_id(SCHEMA), **kw)
    return rap


def test_appariement_complet():
    rap = _apparier(VALIDE, _docs(), ids_attendus={"MNM-000001", "MNM-000002", "MNM-000003", "MNM-000004"})
    assert rap.ok, rap.erreurs
    assert not rap.avertissements, rap.avertissements  # MNM-000004 est « autre » : pas d'extraction attendue


def test_memoire_sans_extraction():
    d = _m(lambda d: d["documents"].pop())(VALIDE)
    strict = _apparier(d, _docs(), ids_attendus={"MNM-000003"})
    souple = _apparier(d, _docs())
    assert any("sans extraction" in e and "MNM-000003" in e for e in strict.erreurs)
    assert souple.ok and any("MNM-000003" in w for w in souple.avertissements)


def test_orphelin_et_aide_sha256():
    d = _m(lambda d: d["documents"][0].update(doc_id="DOC-0cf67b5997241a83"))(VALIDE)
    msg = next(e for e in _apparier(d, _docs()).erreurs if "absents de documents.json" in e)
    assert "DOC-0cf67b5997241a83 = MNM-000001 (via sha256)" in msg


def test_coherences_nb_pages_et_natif_sur_scan():
    d = _m(lambda d: (d["documents"][0].update(nb_pages=9), d["documents"][2].update(source="natif")))(VALIDE)
    rap = _apparier(d, _docs())
    assert rap.ok
    assert any("nb_pages diffère" in w for w in rap.avertissements)
    assert any("source `natif`" in w and "MNM-000003" in w for w in rap.avertissements)


# ------------------------------------------------------------------ assemblage
def _partie(tmp_path, nom, entrees, config=None):
    d = {"version_contrat": "1.0", "documents": entrees}
    if config:
        d["configuration"] = config
    return _ecrire(tmp_path, d, nom)


def test_assembler_union_triee(tmp_path):
    a = _partie(tmp_path, "a.json", [VALIDE["documents"][2], VALIDE["documents"][0]], {"moteur": "x"})
    b = _partie(tmp_path, "b.json", [VALIDE["documents"][1]], {"moteur": "y", "langue": "fra"})
    rap = ec.Rapport()
    config, entrees = ec.assembler_extractions([a, b], "erreur", ["natif"], rap)
    assert rap.ok and [e["doc_id"] for e in entrees] == ["MNM-000001", "MNM-000002", "MNM-000003"]
    assert config == {"moteur": "x", "langue": "fra"} and any("configuration" in w for w in rap.avertissements)


def test_assembler_conflit_erreur_par_defaut(tmp_path):
    a = _partie(tmp_path, "a.json", [VALIDE["documents"][0]])
    b = _partie(tmp_path, "b.json", [VALIDE["documents"][0]])
    rap = ec.Rapport()
    ec.assembler_extractions([a, b], "erreur", ["natif"], rap)
    assert any("présent 2 fois" in e for e in rap.erreurs)


def test_assembler_conflit_priorite(tmp_path):
    ocr = copy.deepcopy(VALIDE["documents"][1])
    ocr["source"] = "ocr_tesseract"
    a = _partie(tmp_path, "a.json", [ocr])
    b = _partie(tmp_path, "b.json", [VALIDE["documents"][1]])  # natif
    rap = ec.Rapport()
    _, entrees = ec.assembler_extractions([a, b], "priorite", ["natif", "ocr_tesseract", "ocr_easyocr"], rap)
    assert rap.ok and len(entrees) == 1 and entrees[0]["source"] == "natif"
    # ex æquo : même source dans les deux fichiers
    rap2 = ec.Rapport()
    ec.assembler_extractions([b, _partie(tmp_path, "c.json", [VALIDE["documents"][1]])], "priorite", ["natif"], rap2)
    assert any("non départageables" in e for e in rap2.erreurs)


def test_assembler_fichier_invalide(tmp_path):
    f = tmp_path / "x.json"
    f.write_text("[1, 2]", encoding="utf-8")
    rap = ec.Rapport()
    ec.assembler_extractions([f], "erreur", [], rap)
    assert not rap.ok


# ------------------------------------------------------------------ catalogue
CONTRAT = {"colonnes": COLONNES, "separateur": ",", "separateur_personnes": " ; "}


def test_contrat_du_depot_est_lu():
    rap = ec.Rapport()
    c = ec.charger_contrat(AXE1 / "contrats" / "catalogue.contrat.json", rap)
    assert rap.ok and c["colonnes"] == COLONNES and c["separateur_personnes"] == " ; "


@pytest.mark.parametrize(
    "modif",
    [
        {"colonnes": ["doc_id", "titre"]},
        {"colonnes": ["doc_id", "doc_id"]},
        {"encodage": "latin-1"},
        {"separateur": ";;"},
        {"colonnes": []},
    ],
)
def test_contrat_invalide(tmp_path, modif):
    base = json.loads((AXE1 / "contrats" / "catalogue.contrat.json").read_text(encoding="utf-8"))
    rap = ec.Rapport()
    ec.charger_contrat(_ecrire(tmp_path, {**base, **modif}, "c.json"), rap)
    assert not rap.ok


def test_lignes_et_quoting_rfc4180(tmp_path):
    docs = {d["doc_id"]: d for d in _docs()}
    lignes, _ = ec.construire_lignes(VALIDE["documents"], docs, CONTRAT)
    assert lignes[0] == [
        "MNM-000001",
        "memoire_001.pdf",
        "Approche par algorithmes génétiques pour l'aide au diagnostic",
        "PÉTÉYÉ Ance ; MBAMÉNOU Ando",
        "LOFONOU Luma",
        "2019",
        "",
        "scan",
        "ocr_tesseract",
    ]
    assert lignes[2] == ["MNM-000003", "memoire_003.pdf", "", "", "", "", "", "scan", "ocr_easyocr"]  # champ inconnu laissé vide
    sortie = tmp_path / "catalogue.csv"
    ec.ecrire_csv(sortie, lignes, CONTRAT)
    brut = sortie.read_bytes()
    assert not brut.startswith(b"\xef\xbb\xbf")
    assert '"Étude de ""l\'IA"", enjeux et perspectives"'.encode() in brut
    assert _lire_csv(sortie)[2][2] == 'Étude de "l\'IA", enjeux et perspectives'
    assert _lire_csv(sortie)[2][4] == "NOULAPEU NGAFFO Armielle ; ABENA Paul"


def test_normalisation_des_espaces_et_nfc():
    e = copy.deepcopy(VALIDE["documents"][0])
    e["champs"]["theme"]["valeur"] = "Deux\nlignes  et  e\u0301"  # « é » décomposé
    lignes, acc = ec.construire_lignes([e], {}, CONTRAT)
    assert lignes[0][2] == "Deux lignes et é" and acc["normalisees"] == 1 and acc["type_pdf_inconnu"] == 1


def test_une_ligne_par_doc_id_et_tri():
    lignes, _ = ec.construire_lignes(list(reversed(VALIDE["documents"])), {}, CONTRAT)
    assert [ligne[0] for ligne in lignes] == ["MNM-000001", "MNM-000002", "MNM-000003"]


@pytest.mark.parametrize("excel", [False, True])
def test_verifier_catalogue_et_bom(tmp_path, excel):
    lignes, _ = ec.construire_lignes(VALIDE["documents"], {}, CONTRAT)
    f = tmp_path / "c.csv"
    ec.ecrire_csv(f, lignes, CONTRAT, excel=excel)
    rap = ec.Rapport()
    ec.verifier_catalogue(f, CONTRAT, 3, rap, excel=excel)
    assert rap.ok, rap.erreurs
    assert f.read_bytes().startswith(b"\xef\xbb\xbf") is excel
    mauvais = ec.Rapport()
    ec.verifier_catalogue(f, CONTRAT, 3, mauvais, excel=not excel)
    assert not mauvais.ok


def test_verifier_catalogue_detecte_les_defauts(tmp_path):
    f = tmp_path / "c.csv"
    f.write_bytes((",".join(COLONNES) + "\r\nMNM-000001,a\r\nMNM-000001,a,b,c,d,e,f,g,h\r\n").encode("utf-8"))
    rap = ec.Rapport()
    ec.verifier_catalogue(f, CONTRAT, 3, rap)
    assert any("colonnes au lieu de" in e for e in rap.erreurs)
    assert any("en double" in e for e in rap.erreurs)
    assert any("pour 3 doc_id attendus" in e for e in rap.erreurs)
    g = tmp_path / "latin.csv"
    g.write_bytes(("doc_id,theme\r\nMNM-000001,é\r\n").encode("latin-1"))
    rap2 = ec.Rapport()
    ec.verifier_catalogue(g, CONTRAT, 1, rap2)
    assert any("non UTF-8" in e for e in rap2.erreurs)


# ------------------------------------------------------------------ CLI
def _cli_base(tmp_path):
    docs = _ecrire(tmp_path, {"version_contrat": "1.0", "documents": _docs()}, "documents.json")
    return docs


def test_cli_exporter_de_bout_en_bout(tmp_path):
    docs = _cli_base(tmp_path)
    a = _partie(tmp_path, "a.json", VALIDE["documents"][:2], {"moteur": "mixte"})
    b = _partie(tmp_path, "b.json", VALIDE["documents"][2:])
    ids = tmp_path / "ids.txt"
    ids.write_text("MNM-000001\nMNM-000002\nMNM-000003\n", encoding="utf-8")
    ext, cat, rapport = tmp_path / "extraction.json", tmp_path / "catalogue.csv", tmp_path / "r.json"
    code = ec.main(
        [
            "exporter",
            "--entrees",
            str(a),
            str(b),
            "--sortie-extraction",
            str(ext),
            "--sortie-catalogue",
            str(cat),
            "--documents",
            str(docs),
            "--ids-attendus",
            str(ids),
            "--rapport-json",
            str(rapport),
        ]
    )
    assert code == 0, json.loads(rapport.read_text(encoding="utf-8"))["erreurs"]
    ecrit = json.loads(ext.read_text(encoding="utf-8"))
    assert ecrit["version_contrat"] == "1.0" and len(ecrit["documents"]) == 3
    lignes = _lire_csv(cat)
    assert lignes[0] == COLONNES
    assert [ligne[0] for ligne in lignes[1:]] == ["MNM-000001", "MNM-000002", "MNM-000003"]
    assert [ligne[7] for ligne in lignes[1:]] == ["scan", "numerique", "scan"]


def test_cli_catalogue_excel(tmp_path):
    docs = _cli_base(tmp_path)
    cat = tmp_path / "catalogue.csv"
    args = ["catalogue", "--extraction", str(CHEMIN_FIXTURE), "--sortie-catalogue", str(cat), "--documents", str(docs), "--excel"]
    assert ec.main(args) == 0
    assert cat.read_bytes().startswith(b"\xef\xbb\xbf")


def test_cli_catalogue_non_ecrit_si_validation_echoue(tmp_path):
    docs = _cli_base(tmp_path)
    ko = _m(lambda d: d["documents"][0]["champs"]["theme"].update(confiance=7))(VALIDE)
    cat = tmp_path / "catalogue.csv"
    extraction = _ecrire(tmp_path, ko, "ko.json")
    args = ["catalogue", "--extraction", str(extraction), "--sortie-catalogue", str(cat), "--documents", str(docs)]
    assert ec.main(args) == 1
    assert not cat.exists()


def test_cli_assemblage_en_conflit_n_ecrit_rien(tmp_path):
    a = _partie(tmp_path, "a.json", [VALIDE["documents"][0]])
    b = _partie(tmp_path, "b.json", [VALIDE["documents"][0]])
    ext = tmp_path / "extraction.json"
    assert ec.main(["assembler", "--entrees", str(a), str(b), "--sortie-extraction", str(ext)]) == 1
    assert not ext.exists()


def test_cli_orphelin_bloque_le_catalogue(tmp_path):
    docs = _cli_base(tmp_path)
    d = _m(lambda d: d["documents"][0].update(doc_id="MNM-999999"))(VALIDE)
    cat = tmp_path / "catalogue.csv"
    extraction = _ecrire(tmp_path, d, "o.json")
    args = ["catalogue", "--extraction", str(extraction), "--sortie-catalogue", str(cat), "--documents", str(docs)]
    assert ec.main(args) == 1
    assert not cat.exists()


def test_catalogue_exemple_a_jour(tmp_path):
    """Le catalogue d'exemple versionné doit être exactement ce que produit le pipeline (octet pour octet)."""
    dossier = Path(__file__).parent / "fixtures" / "extraction"
    cat = tmp_path / "catalogue.csv"
    code = ec.main(
        [
            "catalogue",
            "--extraction",
            str(dossier / "extraction_valide.json"),
            "--sortie-catalogue",
            str(cat),
            "--documents",
            str(dossier / "documents_exemple.json"),
        ]
    )
    assert code == 0
    assert cat.read_bytes() == (dossier / "catalogue_exemple.csv").read_bytes()


def test_cli_sans_documents(tmp_path):
    cat, rapport = tmp_path / "catalogue.csv", tmp_path / "r.json"
    args = ["catalogue", "--extraction", str(CHEMIN_FIXTURE), "--sortie-catalogue", str(cat), "--sans-documents"]
    code = ec.main([*args, "--rapport-json", str(rapport)])
    assert code == 0
    lignes = _lire_csv(cat)
    assert [ligne[0] for ligne in lignes[1:]] == ["MNM-000001", "MNM-000002", "MNM-000003"]
    assert all(ligne[1] == ligne[7] == "" for ligne in lignes[1:]) and lignes[1][8] == "ocr_tesseract"
    avertissements = json.loads(rapport.read_text(encoding="utf-8"))["avertissements"]
    assert any("colonnes filename et type_pdf vides" in a for a in avertissements) and any("sans type_pdf" in a for a in avertissements)


def test_sans_documents_et_documents_incompatibles(tmp_path):
    with pytest.raises(SystemExit):
        ec.main(["valider", "--extraction", str(CHEMIN_FIXTURE), "--sans-documents", "--documents", str(tmp_path / "d.json")])
