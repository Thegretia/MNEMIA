"""Tests de validate_corpus.py : chaque règle a son test (cahier : 1 test par module)."""
import hashlib
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validate_corpus as vc  # noqa: E402

def _pdf_valide() -> bytes:
    """Vrai PDF d'une page, produit par Pillow (accepté aussi par pypdf)."""
    import io
    tampon = io.BytesIO()
    Image.new("RGB", (100, 140), "white").save(tampon, format="PDF")
    return tampon.getvalue()


PDF_MINIMAL = _pdf_valide()


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture
def corpus(tmp_path):
    """Mini-corpus valide : 1 image PNG (mémoire) + 1 PDF (autre)."""
    racine = tmp_path / "data"
    (racine / "pages").mkdir(parents=True)
    Image.new("RGB", (120, 160), "white").save(racine / "pages/S99_M_2026_001.png")
    (racine / "pages/S99_A_2026_002.pdf").write_bytes(PDF_MINIMAL)
    docs = [
        {"doc_id": "S99_M_2026_001", "chemin": "pages/S99_M_2026_001.png",
         "split": "train", "type_reel": "memoire", "origine": "synthetique"},
        {"doc_id": "S99_A_2026_002", "chemin": "pages/S99_A_2026_002.pdf",
         "split": "val", "type_reel": "autre", "origine": "synthetique"},
    ]
    manifeste = racine / "documents.json"
    manifeste.write_text(json.dumps(docs), encoding="utf-8")
    return racine, manifeste, docs


def lancer(corpus, docs=None, empreintes=None):
    racine, manifeste, _ = corpus
    if docs is not None:
        manifeste.write_text(json.dumps(docs), encoding="utf-8")
    _, _, problemes = vc.valider_corpus(racine, manifeste, empreintes)
    return {p.code for p in problemes if p.niveau == "ERREUR"}, \
           {p.code for p in problemes if p.niveau == "AVERT"}


def test_corpus_valide(corpus):
    erreurs, _ = lancer(corpus)
    assert erreurs == set()


def test_fichier_absent(corpus):
    racine, _, docs = corpus
    (racine / "pages/S99_M_2026_001.png").unlink()
    assert "E_FICHIER_ABSENT" in lancer(corpus)[0]


def test_fichier_vide(corpus):
    racine, _, _ = corpus
    (racine / "pages/S99_A_2026_002.pdf").write_bytes(b"")
    assert "E_FICHIER_VIDE" in lancer(corpus)[0]


def test_format_deguise(corpus):
    """Un texte renommé .png doit être refusé : on lit la signature, pas l'extension."""
    racine, _, _ = corpus
    (racine / "pages/S99_M_2026_001.png").write_bytes(b"ceci n'est pas une image")
    assert "E_FORMAT_NON_AUTORISE" in lancer(corpus)[0]


def test_image_corrompue(corpus):
    racine, _, _ = corpus
    p = racine / "pages/S99_M_2026_001.png"
    p.write_bytes(p.read_bytes()[:60])       # PNG coupé net
    assert "E_ILLISIBLE" in lancer(corpus)[0]


def test_pdf_tronque(corpus):
    racine, _, _ = corpus
    (racine / "pages/S99_A_2026_002.pdf").write_bytes(b"%PDF-1.4\n1 0 obj")
    assert "E_ILLISIBLE" in lancer(corpus)[0]


def test_trop_gros(corpus, monkeypatch):
    monkeypatch.setattr(vc, "MAX_OCTETS", 100)
    assert "E_TROP_GROS" in lancer(corpus)[0]


def test_doc_id_format_et_doublon(corpus):
    _, _, docs = corpus
    docs[1]["doc_id"] = "mauvais id"
    assert "E_DOC_ID_FORMAT" in lancer(corpus, docs)[0]
    docs[1] = dict(docs[0])
    assert "E_DOC_ID_DOUBLON" in lancer(corpus, docs)[0]


def test_doc_id_incoherent_avec_type(corpus):
    _, _, docs = corpus
    docs[0]["type_reel"] = "autre"           # doc_id annonce M
    assert "E_DOC_ID_INCOHERENT" in lancer(corpus, docs)[0]


@pytest.mark.parametrize("chemin,code", [
    ("../secret.png", "E_CHEMIN_SORTIE_RACINE"),
    ("/etc/passwd", "E_CHEMIN_ABSOLU"),
    ("C:/Users/x/page.png", "E_CHEMIN_ABSOLU"),
    ("pages\\S99_M_2026_001.png", "E_CHEMIN_BACKSLASH"),
])
def test_chemins_dangereux(corpus, chemin, code):
    _, _, docs = corpus
    docs[0]["chemin"] = chemin
    assert code in lancer(corpus, docs)[0]


def test_origine_reelle_refusee(corpus):
    _, _, docs = corpus
    docs[0]["origine"] = "reel"
    assert "E_ORIGINE_NON_SYNTHETIQUE" in lancer(corpus, docs)[0]


def test_champ_manquant_et_split_invalide(corpus):
    _, _, docs = corpus
    del docs[0]["type_reel"]
    docs[1]["split"] = "split_inconnu"
    erreurs, _ = lancer(corpus, docs)
    assert {"E_CHAMP_MANQUANT", "E_SPLIT_INVALIDE"} <= erreurs


def test_email_dans_manifeste(corpus):
    _, _, docs = corpus
    docs[0]["note"] = "contact : prenom.nom@gmail.com"
    assert "E_DONNEE_PERSONNELLE" in lancer(corpus, docs)[0]


def test_empreinte_ok_puis_modifiee(corpus, tmp_path):
    racine, manifeste, docs = corpus
    # 1. on génère MANIFEST.sha256 à partir du corpus sain
    _, lus, _ = vc.valider_corpus(racine, manifeste, None)
    fichier = racine / "MANIFEST.sha256"
    vc.ecrire_empreintes(lus, fichier)
    assert erreurs_vides(lancer(corpus, empreintes=fichier))
    # 2. on altère un fichier : l'empreinte doit le révéler
    (racine / "pages/S99_A_2026_002.pdf").write_bytes(PDF_MINIMAL + b"\n% modifie\n")
    assert "E_EMPREINTE_DIFFERENTE" in lancer(corpus, empreintes=fichier)[0]


def erreurs_vides(resultat):
    return resultat[0] == set()


def test_empreinte_dans_manifeste(corpus):
    racine, _, docs = corpus
    docs[0]["sha256"] = "0" * 64
    assert "E_EMPREINTE_DIFFERENTE" in lancer(corpus, docs)[0]


def test_doublon_de_contenu_et_orphelin(corpus):
    racine, _, docs = corpus
    (racine / "pages/S99_M_2026_003.png").write_bytes(
        (racine / "pages/S99_M_2026_001.png").read_bytes())
    docs.append({"doc_id": "S99_M_2026_003", "chemin": "pages/S99_M_2026_003.png",
                 "split": "train", "type_reel": "memoire", "origine": "synthetique"})
    (racine / "pages/non_declare.png").write_bytes(
        (racine / "pages/S99_M_2026_001.png").read_bytes())
    _, avert = lancer(corpus, docs)
    assert {"W_DOUBLON_CONTENU", "W_FICHIER_ORPHELIN"} <= avert


def test_cli_codes_de_sortie(corpus, tmp_path):
    racine, manifeste, _ = corpus
    base = ["--racine", str(racine), "--manifeste", str(manifeste), "--logs", str(tmp_path / "logs")]
    assert vc.main(base) == 0
    assert list((tmp_path / "logs").glob("validation_*.log"))
    assert list((tmp_path / "logs").glob("validation_*.json"))
    (racine / "pages/S99_M_2026_001.png").unlink()
    assert vc.main(base) == 1
    assert vc.main(["--racine", str(racine), "--manifeste", str(racine / "absent.json"),
                    "--logs", str(tmp_path / "logs")]) == 2


# ---------- Compatibilité avec le manifest.csv de inventaire.py ----------
CSV_ENTETE = ("document_id,nom_fichier,chemin_relatif,taille_octets,sha256,etat_lecture,"
              "source_kind,document_type,split,anomalie\n")


def ecrire_csv(racine, lignes):
    p = racine / "manifest.csv"
    p.write_text(CSV_ENTETE + "".join(lignes), encoding="utf-8")
    return p


def test_csv_avec_noms_de_colonnes_de_l_inventaire(corpus):
    racine, _, _ = corpus
    f = racine / "pages/S99_M_2026_001.png"
    csv_ = ecrire_csv(racine, [
        f"S99_M_2026_001,x.png,pages/S99_M_2026_001.png,{f.stat().st_size},{sha(f)},ok,synthetic,memoire,train,\n"])
    docs = vc.charger_manifeste(csv_)
    assert docs[0]["doc_id"] == "S99_M_2026_001" and docs[0]["origine"] == "synthetique"
    _, _, pbs = vc.valider_corpus(racine, csv_, None)
    assert not [p for p in pbs if p.niveau == "ERREUR"]


def test_csv_origine_real_refusee(corpus):
    racine, _, _ = corpus
    csv_ = ecrire_csv(racine, ["S99_M_2026_001,x,pages/S99_M_2026_001.png,1,,ok,real,memoire,train,\n"])
    _, _, pbs = vc.valider_corpus(racine, csv_, None)
    assert "E_ORIGINE_NON_SYNTHETIQUE" in {p.code for p in pbs}


def test_phase_inventaire_et_regex_hash(corpus, monkeypatch):
    racine, _, _ = corpus
    f = racine / "pages/S99_M_2026_001.png"
    ident = "DOC-" + sha(f)[:16]
    csv_ = ecrire_csv(racine, [f"{ident},x,pages/S99_M_2026_001.png,1,{sha(f)},ok,,,,\n"])
    monkeypatch.setattr(vc, "DOC_ID_RE", __import__("re").compile(r"^DOC-[0-9a-f]{16}$"))
    monkeypatch.setattr(vc, "CHAMPS_OBLIGATOIRES", vc.CHAMPS_INVENTAIRE)
    _, _, pbs = vc.valider_corpus(racine, csv_, None)
    assert not [p for p in pbs if p.niveau == "ERREUR"]


def test_etat_lecture_illisible_et_doublon_d_identifiant(corpus):
    racine, _, _ = corpus
    f = racine / "pages/S99_M_2026_001.png"
    csv_ = ecrire_csv(racine, [
        f"S99_M_2026_001,x,pages/S99_M_2026_001.png,1,{sha(f)},ok,synthetic,memoire,train,\n",
        f"S99_M_2026_001,y,pages/S99_A_2026_002.pdf,1,,illisible,synthetic,memoire,train,pdf_corrompu\n"])
    _, _, pbs = vc.valider_corpus(racine, csv_, None)
    codes = {p.code for p in pbs}
    assert {"E_DOC_ID_DOUBLON", "E_ETAT_INVENTAIRE", "W_ANOMALIE_INVENTAIRE"} <= codes


def test_format_hors_perimetre_signale(corpus):
    racine, _, _ = corpus
    (racine / "pages/scan.tiff").write_bytes(b"II*\x00")
    assert "W_FORMAT_IGNORE" in lancer(corpus)[1]
