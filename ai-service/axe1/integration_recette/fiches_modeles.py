"""Écrit une fiche par composant de la version figée, à partir des seuls fichiers de résultats.

Usage : ``python -m integration_recette.fiches_modeles --version v0.5.0``.
Aucune valeur n'est saisie à la main : relancer le script après toute
nouvelle mesure met les fiches à jour.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal

RESULTATS = RACINE_AXE1 / "resultats"
DOSSIER = RACINE_AXE1 / "docs" / "fiches_modeles"
journal = configurer_journal("fiches_modeles")


def v(x: float, chiffres: int = 3) -> str:
    return f"{x:.{chiffres}f}".replace(".", ",")


def ic(resume: dict[str, Any], chiffres: int = 3, unite: str = "") -> str:
    suffixe = f"\u00a0{unite}" if unite else ""
    return (
        f"{v(resume['moyenne'], chiffres)}{suffixe} (IC à 95 % {v(resume['ic_bas'], chiffres)} à "
        f"{v(resume['ic_haut'], chiffres)}{suffixe}, n = {resume['n']})"
    )


def fiche(titre: str, sections: list[tuple[str, list[str]]]) -> str:
    lignes = [f"# {titre}", ""]
    for rang, (nom, contenu) in enumerate(sections, start=1):
        lignes += [f"## {rang} {nom}", ""]
        for paragraphe in contenu:
            lignes += [paragraphe, ""]
    return "\n".join(lignes)


def donnees_entrainement(bilan: dict[str, Any]) -> list[str]:
    dev = bilan["developpement"]
    return [
        f"Corpus synthétique uniquement (générateur ReportLab, scans simulés), aucun document réel. Développement : {dev['documents']} "
        f"documents, validation croisée stratifiée groupée en 5 plis, 3 graines. Test scellé de {bilan['test_scelle']['documents']} "
        "documents jamais utilisé pour l'entraînement ni le réglage.",
    ]


def fiches(version: str) -> dict[str, str]:
    analyse = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")
    empreintes = lire_json(RESULTATS / "1_2_classification" / f"empreintes_poids_{version}.json")
    bilan = lire_json(RESULTATS / "1_1_corpus" / "bilan_decoupage.json")
    detection = lire_json(RESULTATS / "1_3_detection" / "comparaison_detecteurs.json")
    moteurs = lire_json(RESULTATS / "1_4_extraction" / "comparaison_moteurs.json")
    bout = lire_json(RESULTATS / "1_4_extraction" / "bout_en_bout_validation.json")
    o5 = lire_json(RESULTATS / "recette" / "mesure_o5_validation.json")
    fusion = analyse["fusion"]["regle"]
    sorties: dict[str, str] = {}

    for nom, role in (("tfidf_lr", "texte"), ("pixels_lr", "image")):
        m = analyse["modeles"][nom]
        ((fichier, sha),) = empreintes[nom].items()
        usage = (
            "Branche principale : décide seule dès que le document porte au moins 20 caractères de texte (poids de l'image 0 après fusion)."
            if role == "texte"
            else "Branche de secours : décide seule quand le document n'a pas de texte exploitable."
        )
        performances = [
            f"AUC en validation croisée : {ic(m['auc_cv'])}.",
            f"Précision moyenne en validation croisée : {ic(m['precision_moyenne_cv'])}.",
            f"AUC sur le découpage par année : {ic(m['auc_temporel'])}.",
            f"Temps d'inférence par document : {ic(m['temps_inference_ms_par_doc'], 2, 'ms')}.",
        ]
        if role == "texte":
            performances.append(
                f"Seuil réglé hors pli : {v(fusion['seuil'], 4)} ; rappel {v(fusion['hors_pli_au_seuil']['rappel'])} et précision "
                f"{v(fusion['hors_pli_au_seuil']['precision'])} sur {analyse['n_documents']} documents."
            )
        else:
            seul = fusion["image_seule_hors_pli"]
            performances.append(
                f"Seuil image seule : {v(fusion['seuil_image_seule'], 4)} ; rappel {v(seul['rappel'])}, précision {v(seul['precision'])} "
                f"({seul['fp']} faux positifs, {seul['fn']} faux négatifs sur {analyse['n_documents']} documents)."
            )
        if role == "texte":
            limites = ["Le score parfait tient au vocabulaire du générateur synthétique : il ne prédit pas le score sur de vrais mémoires."]
        else:
            limites = [
                "Précision faible : utilisée seule, la branche image laisse passer beaucoup de documents qui ne sont pas des mémoires."
            ]
        limites.append("Les vrais mémoires sont évalués à part (protocole_donnees_reelles.md).")
        sorties[f"classification_{nom}.md"] = fiche(
            f"Fiche du modèle {nom}, version {version}",
            [
                (
                    "Identité",
                    [f"Fichier `{fichier}`, SHA-256 `{sha}`.", "Régression logistique scikit-learn 1.10.0, licence BSD-3-Clause."],
                ),
                ("Usage prévu", [usage, "Hors usage : tout autre type de document que les mémoires et rapports du département."]),
                ("Données d'entraînement", donnees_entrainement(bilan)),
                ("Performances", performances),
                ("Limites", limites),
                ("Sécurité", ["Fichier joblib (pickle) : l'empreinte est vérifiée contre le registre avant tout chargement."]),
            ],
        )

    h = detection["methodes"]["heuristique"]
    ap = ", ".join(f"{classe} {v(valeur)}" for classe, valeur in h["ap50_par_classe"].items())
    sorties["detection_heuristique.md"] = fiche(
        f"Fiche du détecteur heuristique, version {version}",
        [
            ("Identité", ["Règles de mise en page écrites pour le projet, sans poids appris. Code du dépôt."]),
            ("Usage prévu", ["Repérer les zones THEME, AUTEURS, ENCADRANTS et ANNEE sur la couverture d'un mémoire."]),
            ("Conception", ["Règles écrites en inspectant les plis 1 à 3 ; le pli 0 de validation n'a jamais été regardé."]),
            (
                "Performances",
                [
                    f"mAP@0,5 sur {detection['n_validation']} couvertures de validation : {v(h['map50'])} "
                    f"(IC bootstrap {v(h['ic95_bootstrap'][0])} à {v(h['ic95_bootstrap'][1])}).",
                    f"AP@0,5 par classe : {ap}.",
                    f"Temps CPU : {v(h['temps_cpu_s_par_page'] if isinstance(h['temps_cpu_s_par_page'], float) else h['temps_cpu_s_par_page']['moyenne'])} s par page.",
                    "YOLOv8n fait un peu mieux sans écart significatif ; il reste le candidat de repli (journal, D10).",
                ],
            ),
            ("Limites", ["Taillé pour les gabarits du générateur : à revoir sur les vrais gabarits avant toute conclusion."]),
        ],
    )

    t = moteurs["moteurs"]["tesseract"]
    sorties["extraction_tesseract.md"] = fiche(
        f"Fiche de l'extraction par Tesseract, version {version}",
        [
            (
                "Identité",
                ["Tesseract 5.3.4, modèle fra, LSTM (--oem 1), --psm 6. Licence Apache-2.0. Prétraitement « fond », marge 0,005."],
            ),
            ("Usage prévu", ["Lire les zones détectées sur les scans ; les PDF numériques passent par la couche texte."]),
            (
                "Performances",
                [
                    f"Sur {moteurs['n_documents']} mémoires scannés, boîtes vraies : CER {ic(t['cer_moyen_par_document'], 4)} ; "
                    f"champs exacts {v(t['exactitude_champs'])} sur {t['n_champs']}.",
                    f"De bout en bout avec le détecteur retenu : {v(bout['exactitude_globale'])} de champs exacts sur {bout['n_champs']} "
                    f"(IC {v(bout['ic95_bootstrap_documents'][0])} à {v(bout['ic95_bootstrap_documents'][1])}).",
                    f"Temps CPU d'OCR par page : {ic(t['temps_cpu_s_par_page'], 2, 's')}.",
                ],
            ),
            ("Limites", ["La petite zone ANNEE est la plus fragile sur les scans (journal, J3)."]),
        ],
    )

    sorties["chaine_complete.md"] = fiche(
        f"Fiche de la chaîne complète, version {version}",
        [
            (
                "Temps sans GPU (O5)",
                [
                    f"Processeur {o5['processeur']}, {o5['processeurs_logiques']} processeurs logiques, un fil PyTorch, "
                    f"{o5['n_documents']} documents de validation.",
                    f"Par page : {ic(o5['global_s_par_page'], 3, 's')}, maximum {v(o5['global_s_par_page_max'], 2)} s.",
                    f"Par document : {ic(o5['global_s_par_document'], 2, 's')}, maximum {v(o5['global_s_par_document_max'], 2)} s.",
                    f"Objectif : moins de {v(o5['objectif_s_par_page'], 0)} s par page.",
                ],
            ),
            ("Composants", ["classification_tfidf_lr.md, classification_pixels_lr.md, detection_heuristique.md, extraction_tesseract.md."]),
        ],
    )
    return sorties


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--version", default="v0.5.0")
    arguments = analyseur.parse_args()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, texte in fiches(arguments.version).items():
        Path(DOSSIER / nom).write_text(texte, encoding="utf-8")
        journal.info("fiche écrite : %s", nom)


if __name__ == "__main__":
    main()
