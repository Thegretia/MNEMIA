from pathlib import Path

from commun.config import RACINE_AXE1
from integration_recette.controle_style import controler_fichier, corriger_markdown, fichiers


def test_violations_detectees(tmp_path: Path) -> None:
    fichier = tmp_path / "a.md"
    fichier.write_text("Résultat: 0.85\nUn tiret — ici\n-----\nIl est important de noter ceci.\n", encoding="utf-8")
    regles = {v.regle for v in controler_fichier(fichier)}
    assert "espace insécable manquante" in regles
    assert "point décimal" in regles
    assert "tiret long ou demi-cadratin" in regles
    assert "séparateur décoratif" in regles
    assert any(r.startswith("formulation proscrite") for r in regles)


def test_correction_des_espaces_insecables(tmp_path: Path) -> None:
    fichier = tmp_path / "b.md"
    fichier.write_text("Critère : rappel; seuil?\n`code: brut`\n", encoding="utf-8")
    corriger_markdown(fichier)
    texte = fichier.read_text(encoding="utf-8")
    assert "Critère : rappel ; seuil ?" in texte
    assert "`code: brut`" in texte
    assert controler_fichier(fichier) == []


def test_code_markdown_ignore(tmp_path: Path) -> None:
    fichier = tmp_path / "c.md"
    fichier.write_text("```bash\nexport A=1.5; echo ok\n```\n", encoding="utf-8")
    assert controler_fichier(fichier) == []


def test_numeros_de_section_et_versions_acceptes(tmp_path: Path) -> None:
    fichier = tmp_path / "d.md"
    fichier.write_text("### 8.5 Mesure\nSous-axe 1.2, CDC §11.2, version 1.0, Python 3.12.\n", encoding="utf-8")
    assert controler_fichier(fichier) == []
    fichier.write_text("Rappel de 0.9 et temps de 12.35 s.\n", encoding="utf-8")
    assert [v.regle for v in controler_fichier(fichier)] == ["point décimal"]


def test_axe_sans_violation() -> None:
    """Règle 9 : aucun fichier livré ne contient de violation."""
    violations = [v for f in fichiers([RACINE_AXE1]) for v in controler_fichier(f)]
    assert [f"{v.fichier.relative_to(RACINE_AXE1)}:{v.ligne}: {v.regle}" for v in violations] == []
