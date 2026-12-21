from pathlib import Path

from integration_recette.controle_style import controler_fichier, corriger_markdown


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
