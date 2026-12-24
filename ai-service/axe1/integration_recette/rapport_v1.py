"""Rapport de 5 pages de l'axe 1 pour la livraison v1.0.

Toutes les valeurs sont lues dans ``resultats/`` au moment de la génération.
Les sorties publiables des vrais mémoires (``resultats/donnees_reelles``) sont
intégrées si elles existent ; sinon la section le dit. Le rapport ne
présente aucune décision comme prise tant qu'elle n'est pas consignée au
journal : le contenu de v1.0 et la validation de D13 y restent décrits comme
en attente.

Usage : ``python -m integration_recette.rapport_v1 [--sortie docs/rapport_axe1_v1.pdf]``.
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any

from reportlab.lib.units import cm
from reportlab.platypus import CondPageBreak

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal
from integration_recette.rapport_pdf import FIGURES, RESULTATS, Rapport, date_fr, p_val, v

SORTIE_V1 = RACINE_AXE1 / "docs" / "rapport_axe1_v1.pdf"
REELLES = RESULTATS / "donnees_reelles"
PAGES_MAX = 5
journal = configurer_journal("rapport_v1")


def _ic(m: dict[str, Any], decimales: int = 3) -> str:
    return f"{v(m['moyenne'], decimales)} ({v(m['ic_bas'], decimales)} à {v(m['ic_haut'], decimales)})"


def _wilson(bloc: dict[str, Any]) -> str:
    bas, haut = bloc["wilson95"]
    return f"{v(bloc['taux'], 3)} ({bloc.get('succes', bloc.get('cas'))} sur {bloc['n']}, Wilson {v(bas, 3)} à {v(haut, 3)})"


def section_objet(r: Rapport) -> None:
    r.para(
        "Ce rapport présente le pipeline de l'axe 1 : classification mémoire ou autre document, localisation des zones THEME, "
        "AUTEURS, ENCADRANTS et ANNEE, OCR et extraction des champs, production de catalogue.csv. Chaque choix y est appuyé par "
        "la mesure qui le justifie. Toutes les valeurs proviennent des fichiers de résultats du dépôt, produits par ses scripts ; "
        "aucune n'est estimée à la main. Le test scellé n'a servi à aucune décision."
    )
    r.h1("1 Méthode commune")
    r.liste(
        [
            "Règles de décision écrites et commitées avant les mesures (docs/regles_decision.md) ; chaque amendement est daté, "
            "justifié au journal (docs/journal_decisions.md) et commité avant la mesure qu'il concerne.",
            "Toutes les options d'une décision sont mesurées sur les mêmes documents, plis et graines : validation croisée "
            "stratifiée groupée par document à 5 plis, graines 11, 22 et 33, soit 15 mesures appariées.",
            "Comparaison par le test t corrigé de Nadeau et Bengio (alpha 0,05) ; si l'écart n'est pas significatif, l'option "
            "la plus simple et la plus rapide est retenue.",
            "Aucune fuite : doublons regroupés avant le découpage, pages d'un même document du même côté, seuils et poids de "
            "fusion réglés sur le développement seulement.",
        ]
    )


def _d13_validee() -> bool:
    """Vrai si l'entrée D13 du journal porte sa validation."""
    chemin = RACINE_AXE1 / "docs" / "journal_decisions.md"
    if not chemin.exists():
        return False
    texte = chemin.read_text(encoding="utf-8")
    debut = texte.find("\n## D13 ")
    if debut < 0:
        return False
    fin = texte.find("\n## ", debut + 1)
    return "\nValidation" in texte[debut : fin if fin > 0 else None]


def section_corpus(r: Rapport) -> None:
    bilan = lire_json(RESULTATS / "1_1_corpus" / "bilan_decoupage.json")
    doublons = lire_json(RESULTATS / "1_1_corpus" / "analyse_doublons.json")
    lisibilite = lire_json(RESULTATS / "1_1_corpus" / "lisibilite_synthese.json")
    t = bilan["test_scelle"]["strates"]
    r.h1("2 Sous-axe 1.1 Corpus, doublons et test scellé")
    r.para(
        f"Le corpus de recette est synthétique : {bilan['documents_total']} documents rendus en PDF numériques et en scans "
        "simulés, avec vérités terrain écrites à la génération. La signature des doublons retenue est le texte de couverture "
        f"(seuil {v(doublons['texte_couverture']['seuil'], 4)}) : c'est la seule qui sépare les 12 paires injectées des paires "
        "distinctes, dHash et densité d'encre confondant des dizaines de milliers de paires. Le développement compte "
        f"{bilan['developpement']['documents']} documents en 5 plis ; le test scellé en compte {bilan['test_scelle']['documents']} "
        f"(mémoires : {t['memoire|numerique']} numériques, {t['memoire|scan']} scannés ; autres : {t['autre|numerique']} et "
        f"{t['autre|scan']}). Avec le prétraitement retenu, {v(lisibilite['part_exploitable'] * 100, 1)} % des "
        f"{lisibilite['pages_avec_cer']} pages scannées sont exploitables (erreur caractères au plus 0,10), contre "
        f"{v(lisibilite['part_exploitable_sans_pretraitement'] * 100, 1)} % sans."
    )
    r.para(
        "L'archive d'origine du test scellé n'est plus disponible et sa régénération n'est pas identique octet pour octet, "
        "bien que le contenu des images le soit. "
        + (
            "Le rescellement sur l'archive régénérée est consigné et validé dans l'entrée D13. "
            if _d13_validee()
            else "Le rescellement est proposé dans l'entrée D13, en attente de validation du responsable d'axe. "
        )
        + "Avant l'ouverture unique, l'archive est chiffrée (AES-256-GCM, clé dérivée par scrypt) "
        "par sous_axe_1_1_corpus/chiffrer_scelle.py "
        "et son empreinte publiée est vérifiée avant chaque déchiffrement."
    )


def section_classification(r: Rapport) -> None:
    a = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")
    tr = lire_json(RESULTATS / "1_2_classification" / "transfert_imagenet_20261219.json")
    r.h1("3 Sous-axe 1.2 Classification mémoire ou autre document")
    noms = [
        ("tfidf_lr", "TF-IDF + régression logistique"),
        ("gru", "GRU sur le texte"),
        ("pixels_lr", "Pixels réduits + régression logistique"),
        ("mobilenetv3", "MobileNetV3-Small sans préentraînement"),
        ("mobilenetv3_std_aug", "MobileNetV3-Small, augmentation"),
    ]
    lignes = [["Branche", "Modèle", "AUC hors pli (IC 95 %), n = 15", "Inférence par document"]]
    for cle, nom in noms:
        m = a["modeles"][cle]
        temps = m.get("temps_inference_ms_par_doc", {}).get("moyenne")
        lignes.append(
            [
                "texte" if cle in ("tfidf_lr", "gru") else "image",
                nom,
                _ic(m["auc_cv"]),
                f"{v(temps, 2)} ms" if temps is not None else "non mesuré",
            ]
        )
    lignes.append(["image", "MobileNetV3-Large, transfert ImageNet", _ic(tr["auc_cv"]), "non mesuré"])
    r.tableau(f"Classifieurs sur {tr['documents']} documents du développement ({tr['memoires']} mémoires).", lignes, [1.8, 5.7, 5, 3.3])
    c, ct = a["comparaisons"], tr["comparaisons"]
    r.para(
        f"Preuves : GRU contre TF-IDF, différence {v(c['gru_contre_tfidf_lr']['difference_moyenne'])}, "
        f"p = {v(c['gru_contre_tfidf_lr']['p'], 2)}. MobileNetV3 en transfert ImageNet contre pixels, différence "
        f"{v(ct['mobilenetv3_imagenet_contre_pixels_lr']['difference_moyenne'])}, p = "
        f"{v(ct['mobilenetv3_imagenet_contre_pixels_lr']['p'], 3)} ; contre MobileNetV3 sans préentraînement, p = "
        f"{p_val(ct['mobilenetv3_imagenet_contre_mobilenetv3']['p'])}. Le transfert corrige l'échec de l'entraînement depuis "
        "zéro, mais son avantage sur les pixels n'est pas significatif : la règle 4.2 conserve les pixels (entrée D16)."
    )
    f = a["fusion"]["regle"]
    fp = tr["fusion_plan_gru"]
    r.para(
        f"Fusion : calibration de Platt hors pli puis moyenne pondérée. Pour la paire de la règle (TF-IDF et pixels) comme pour "
        f"la paire du plan (GRU et MobileNetV3 en transfert), le poids optimal de l'image est {v(fp['poids_image'], 1)} : le texte "
        f"suffit dès qu'il existe, l'image sert de repli pour un document sans texte exploitable. Le seuil est réglé au rappel "
        f"0,90 sur les prédictions hors pli : {v(f['seuil'], 4)} pour la paire de la règle, rappel "
        f"{v(f['hors_pli_au_seuil']['rappel'], 2)} et précision {v(f['hors_pli_au_seuil']['precision'], 2)}. Une AUC de 1,0 "
        "en texte montre que la tâche est facile sur le synthétique ; elle ne prouve rien sur de vrais mémoires."
    )


def section_detection(r: Rapport) -> None:
    comp = lire_json(RESULTATS / "1_3_detection" / "comparaison_detecteurs.json")
    r.h1("4 Sous-axe 1.3 Détection des zones")
    lignes = [["Méthode", "mAP à IoU 0,5", "IC bootstrap 95 %", "Temps CPU par page"]]
    for nom, m in comp["methodes"].items():
        if "map50" not in m:
            continue
        ic = m.get("ic95_bootstrap", [float("nan"), float("nan")])
        lignes.append([nom.replace("_", " "), v(m["map50"]), f"{v(ic[0])} à {v(ic[1])}", f"{v(m['temps_cpu_s_par_page'], 3)} s"])
    r.tableau(f"Détection des quatre zones sur {comp['n_validation']} couvertures du pli de validation.", lignes, [5, 3, 4.5, 3.5])
    differences = [comp["comparaisons"][f"{nom}_moins_heuristique"] for nom in comp["methodes"] if nom.startswith("yolov8n_graine_")]
    r.para(
        f"YOLOv8n (licence AGPL-3.0) n'est retenu que s'il dépasse significativement la meilleure méthode sous licence permissive. "
        f"Pour aucune des 3 graines l'intervalle de la différence avec l'heuristique n'exclut zéro (bornes basses de "
        f"{v(min(d['ic_bas'] for d in differences))} à {v(max(d['ic_bas'] for d in differences))}). Choix : "
        f"« {comp['decision']['retenu']} », sans entraînement. Les poids YOLOv8n sont produits par le notebook Colab "
        "notebooks/1_3_yolo_poids_colab.ipynb pour être versionnés avec leur empreinte ; ils ne servent pas au pipeline."
    )
    r.figure(FIGURES / "figure_4_detection_map.png", "Figure 1. mAP à IoU 0,5 par méthode de détection, avec l'objectif O2 (0,40).", 9)


def section_extraction(r: Rapport) -> None:
    pre = lire_json(RESULTATS / "1_4_extraction" / "pretraitement_confirmation_permutation.json")
    marge = lire_json(RESULTATS / "1_4_extraction" / "marge_recadrage.json")
    moteurs = lire_json(RESULTATS / "1_4_extraction" / "comparaison_moteurs.json")
    explo = lire_json(RESULTATS / "1_4_extraction" / "orientation_osd.json")
    confi = lire_json(RESULTATS / "1_4_extraction" / "orientation_osd_confirmation.json")
    bout = lire_json(RESULTATS / "1_4_extraction" / "bout_en_bout_validation.json")
    r.h1("5 Sous-axe 1.4 OCR et extraction des champs")
    a, f = pre["variantes"]["aucun"], pre["variantes"]["fond"]
    t, e = moteurs["moteurs"]["tesseract"], moteurs["moteurs"]["easyocr"]
    m = marge["marges"]
    ce = confi["au_seuil_de_la_regle"]
    ee = explo["au_seuil_de_la_regle"]
    r.tableau(
        "Choix du sous-axe 1.4, chacun mesuré contre ses alternatives sur les mêmes pages.",
        [
            ["Décision", "Mesure", "Choix"],
            [
                "Prétraitement",
                f"erreur caractères {v(a['cer']['moyenne'], 4)} sans, {v(f['cer']['moyenne'], 4)} avec normalisation du fond "
                f"({pre['pages']} pages, permutation unilatérale p = {p_val(f['p_unilaterale'])})",
                "normalisation du fond",
            ],
            [
                "Moteur OCR",
                f"EasyOCR n'est pas meilleur que Tesseract (Wilcoxon p = {v(moteurs['wilcoxon_easyocr_inferieur'], 2)}) ; "
                f"{v(e['temps_cpu_s_par_page']['moyenne'], 2)} s contre {v(t['temps_cpu_s_par_page']['moyenne'], 2)} s par page",
                "Tesseract",
            ],
            [
                "Marge de recadrage",
                f"champs exacts {v(m['0.0']['exactitude'])} sans marge, {v(m['0.005']['exactitude'])} à 0,005 "
                f"({marge['n_documents']} mémoires, McNemar p = {p_val(marge['mcnemar_meilleure_contre_0']['p'])})",
                v(marge["retenue"]),
            ],
            [
                "Remise à l'endroit (OSD)",
                f"exploration au seuil {v(ee['seuil'], 1)} : {_wilson(ee['tournees_remises'])}, règle non atteinte ; confirmation "
                f"au seuil {v(ce['seuil'], 1)} sur un échantillon disjoint : {_wilson(ce['tournees_remises'])}, pages droites tournées "
                f"à tort {ce['droites_tournees_a_tort']['cas']} sur {ce['droites_tournees_a_tort']['n']}, "
                f"{v(confi['temps_cpu_s_par_page']['moyenne'], 2)} s par page",
                "retenue au seuil 0,5 pour v1.0 (D17)",
            ],
        ],
        [3, 10, 3.5],
    )
    r.para(
        "Le seuil OSD a été abaissé de 2,0 à 0,5 après l'échantillon d'exploration, par un amendement daté et commité avant "
        "la confirmation (règles, section 10) ; l'entrée D17 du journal en donne la raison. Ce point répond aux pages tournées "
        "de 90 degrés observées dans les vrais mémoires."
    )
    r.figure(
        FIGURES / "figure_2_pretraitement_cer.png",
        "Figure 2. Erreur caractères moyenne de Tesseract par prétraitement, échantillon d'exploration des scans.",
        10,
    )
    r.para(
        f"Bout en bout sur les {bout['n_documents']} mémoires du pli de validation ({bout['n_champs']} champs) : "
        f"{v(bout['exactitude_globale'])} de champs exacts (IC bootstrap par document {v(bout['ic95_bootstrap_documents'][0])} à "
        f"{v(bout['ic95_bootstrap_documents'][1])}), soit {v(bout['exactitude_par_source']['natif'])} pour les PDF numériques et "
        f"{v(bout['exactitude_par_source']['ocr_tesseract'])} pour les scans. Par champ : "
        + ", ".join(f"{c} {v(x)}" for c, x in bout["exactitude_par_champ"].items())
        + "."
    )


def _version(config: Any) -> str:
    return "v" + str(config.section("projet")["version_recette"]).removeprefix("v")


def _mesure_o5(config: Any) -> dict[str, Any]:
    """Mesure O5 de la version de la recette si elle existe, sinon la mesure de référence."""
    propre = RESULTATS / "recette" / f"mesure_o5_validation_{_version(config)}.json"
    return lire_json(propre if propre.exists() else RESULTATS / "recette" / "mesure_o5_validation.json")


def _decision_v1() -> bool:
    """Vrai si le contenu de v1.0 est consigné au journal (entrée D18)."""
    journal_decisions = RACINE_AXE1 / "docs" / "journal_decisions.md"
    return journal_decisions.exists() and "\n## D18 " in journal_decisions.read_text(encoding="utf-8")


def section_integration(r: Rapport, config: Any) -> None:
    o5 = _mesure_o5(config)
    r.h1("6 Intégration, boucle contrôlée et versions")
    r.para(
        "La commande « python -m integration_recette.pipeline » traite un dossier de PDF et écrit predictions.json, "
        "extraction.json et catalogue.csv selon les contrats gelés. Elle fonctionne depuis un clone neuf : la version publiée "
        "(modeles_publies/, manifeste version.json avec l'empreinte SHA-256 de chaque poids) est vérifiée avant chargement. "
        "L'ajout d'un document est automatique et ne modifie aucun poids. Un changement de poids passe par la boucle contrôlée : "
        "file de vérification des pages à faible confiance, corrections versionnées, réentraînement par script, promotion "
        "seulement si le candidat bat le modèle actif sur la référence figée sans régression, avec validation nominative et "
        "retour arrière. Un réentraînement automatique sans contrôle est écarté."
    )
    g = o5["global_s_par_page"]
    r.para(
        f"Temps (O5) : {v(g['moyenne'], 2)} s CPU par page en moyenne (IC {v(g['ic_bas'], 2)} à {v(g['ic_haut'], 2)}, maximum "
        f"{v(o5['global_s_par_page_max'], 2)} s, n = {o5['n_documents']} documents, version {o5['version']}) sur "
        f"{o5['processeurs_logiques']} processeurs logiques, pour un plafond de 30 s ; la remise à l'endroit ajoute environ "
        "0,2 s par page scannée."
    )
    manifeste = RACINE_AXE1 / "modeles_publies" / _version(config) / "version.json"
    if _decision_v1() and manifeste.exists():
        r.para(
            f"Version publiée : {_version(config)}, {lire_json(manifeste)['origine']}. Le choix de ce contenu est consigné dans "
            "l'entrée D18 du journal, avec sa raison, ses mesures et le nom de la personne qui l'a pris. L'étiquette v1.0 est "
            "posée sur cette version après l'ouverture unique du test scellé."
        )
    else:
        r.para(
            f"Version de travail : {_version(config)}. Deux contenus de v1.0 sont prêts, testés de bout en bout et soumis au "
            "responsable d'axe : la paire de la règle (TF-IDF et pixels, poids de v0.5.0) et la paire du plan (GRU et "
            "MobileNetV3 en transfert, exigée par le noyau de l'énoncé, sans perte mesurée)."
        )


def _intervalle(bornes: list[float], decimales: int = 3) -> str:
    return f"{v(bornes[0], decimales)} à {v(bornes[1], decimales)}"


def section_reelles(r: Rapport) -> None:
    r.h1("7 Vrais mémoires du département")
    r.para(
        "Les mémoires ont été collectés à la bibliothèque sous la supervision du département. Aucune donnée nominative "
        "n'entre dans le dépôt : les documents sont désignés par un identifiant de travail, l'annotation reste dans le dossier "
        "privé, et seuls des effectifs, taux, temps et intervalles sont publiés. Ces mesures portent sur un sous-ensemble "
        "provisoire ; le partage développement et lot scellé réel n'est pas encore figé."
    )
    fichiers = {nom: REELLES / f"{nom}.json" for nom in ("annotation_effectifs", "ocr_camscanner_14dec", "temps_v0.5.0_sous_ensemble")}
    if not any(f.exists() for f in fichiers.values()):
        r.para("Les sorties publiables n'étaient pas disponibles à la génération de ce rapport ; aucun chiffre n'est donné.")
        return
    lignes = [["Mesure", "Valeur (IC 95 %)", "Effectif"]]
    comparaison = REELLES / "comparaison_versions_developpement.json"
    if comparaison.exists():
        versions = lire_json(comparaison)["versions"]
        for nom, libelle in (("v1.0.0", "v1.0.0, recette"), ("v1.2.0 avant correctif d'orientation", "v1.2.0, candidate")):
            c = versions[nom]["controle"]
            valeur = f"{v(c['champs_exacts'])} ({_intervalle(c['ic95_bootstrap_documents'])})"
            lignes.append([f"Champs exacts, {libelle}", valeur, f"{c['documents']} mémoires, contrôle ; transcription à relire"])
    if fichiers["annotation_effectifs"].exists():
        ann = lire_json(fichiers["annotation_effectifs"])
        c = ann["corpus_inventorie"]
        lignes += [
            ["Documents inventoriés, dont scans", f"{c['documents']}, dont {c['scans']}", "documents"],
            ["Couverture absente du fichier", str(c["sans_couverture"]), f"{c['documents']} documents"],
            ["Pages tournées de 90 degrés", str(c["pages_tournees_90_degres"]), f"{c['documents']} documents"],
        ]
        d = ann.get("d15")
        if d:
            lignes.append(
                [
                    "Mémoires en plusieurs fichiers",
                    f"{d['memoires_en_plusieurs_fichiers']} ({d['documents_concernes']} fichiers)",
                    f"coupés par le partage : {d['memoires_coupes_partage_d14']} avant D15, {d['memoires_coupes_partage_d15']} après",
                ]
            )
    if fichiers["ocr_camscanner_14dec"].exists():
        o = lire_json(fichiers["ocr_camscanner_14dec"])
        effectif = f"{o['pages_evaluees']} photos, {o['couvertures_distinctes']} couvertures"
        lignes += [
            ["OCR des photos : erreur caractères du thème", f"{v(o['cer_theme_moyen'])} ({_intervalle(o['cer_theme_ic95'])})", effectif],
            ["OCR des photos : thème exact", f"{v(o['theme_exact_apres_normalisation'])} ({_intervalle(o['theme_exact_ic95'])})", effectif],
            [
                "OCR des photos : tous les auteurs retrouvés",
                f"{v(o['auteurs_tous_retrouves'])} ({_intervalle(o['auteurs_ic95'])})",
                effectif,
            ],
            ["OCR des photos : année retrouvée", f"{v(o['annee_retrouvee'])} ({_intervalle(o['annee_ic95'])})", effectif],
        ]
    depassements = ""
    if fichiers["temps_v0.5.0_sous_ensemble"].exists():
        t = lire_json(fichiers["temps_v0.5.0_sous_ensemble"])
        n_lents = t.get("documents_au_dela_de_30_s_par_page_lue")
        if n_lents is not None:
            depassements = f"Documents au-delà de 30 s par page lue : {n_lents} sur {t['global']['n_documents']}."
        for cle, nom in (("numerique", "PDF numériques"), ("scan", "scans")):
            bloc = t["par_type"][cle]
            m = bloc["cpu_s_par_page_lue"]
            lignes.append(
                [
                    f"Temps CPU de v0.5.0 par page lue, {nom}",
                    f"{v(m['moyenne'], 2)} s ({_intervalle(m['ic95'], 2)})",
                    f"{bloc['n_documents']} documents",
                ]
            )
    r.tableau("Vrais mémoires : inventaire, annotation et mesures publiables du 19 décembre 2026.", lignes, [6.5, 4.5, 5.5])
    r.para(
        "Les photos de couvertures prises au téléphone sont lues correctement pour l'année et les auteurs ; le thème exact "
        "reste la difficulté principale. " + depassements + " Le rappel et l'exactitude des champs "
        "sur les vrais mémoires seront mesurés quand le corpus complet sera inventorié et annoté, puis une seule fois sur le "
        "lot scellé réel."
    )


def section_objectifs(r: Rapport, config: Any) -> None:
    fusion = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")["fusion"]["regle"]
    detection = lire_json(RESULTATS / "1_3_detection" / "comparaison_detecteurs.json")
    bout = lire_json(RESULTATS / "1_4_extraction" / "bout_en_bout_validation.json")
    o5 = _mesure_o5(config)
    # Garde le titre avec son tableau.
    r.elements.append(CondPageBreak(6 * cm))
    r.h1("8 Objectifs de recette et suite")
    scelle = _resultats_scelles()
    entete = ["Objectif", "Cible", "Développement"] + (["Test scellé (IC 95 %)"] if scelle else [])
    lignes = [
        ["O1 rappel mémoire", "au moins 0,85", f"{v(fusion['hors_pli_au_seuil']['rappel'], 2)} hors pli"],
        ["O2 mAP des zones", "au moins 0,40", f"{v(detection['methodes'][detection['decision']['retenu']]['map50'])} (heuristique)"],
        ["O3 champs exacts", "au moins 0,55", f"{v(bout['exactitude_globale'])} de bout en bout"],
        ["O5 temps par page", "moins de 30 s sans GPU", f"{v(o5['global_s_par_page']['moyenne'], 2)} s"],
    ]
    if scelle:
        for ligne, valeur in zip(lignes, _colonne_scellee(scelle), strict=True):
            ligne.append(valeur)
    r.tableau(
        "Objectifs du plan collectif, mesurés sur le développement synthétique"
        + (
            f" et, une seule fois, sur le test scellé ({scelle['n_documents']} documents, {scelle['n_memoires']} mémoires)."
            if scelle
            else " ; la mesure finale se fait une seule fois sur le test scellé."
        ),
        [entete, *lignes],
        [3.6, 3.6, 4.2, 5.1] if scelle else [4, 4, 8.5],
    )
    r.liste(
        [
            *(
                []
                if scelle
                else [
                    "Ouverture unique du test scellé sur la version figée, avec le nom de la personne qui l'autorise, puis "
                    "catalogue.csv du test scellé et étiquette v1.0."
                ]
            ),
            "Évaluation des vrais mémoires : annotation à l'aveugle, mesure sur la partie développement, lot scellé réel une fois.",
        ]
    )


def _resultats_scelles() -> dict[str, Any] | None:
    chemin = RESULTATS / "recette" / "test_scelle_resultats.json"
    return lire_json(chemin) if chemin.is_file() else None


def _colonne_scellee(s: dict[str, Any]) -> list[str]:
    """Valeurs du test scellé dans l'ordre O1, O2, O3, O5, avec intervalle ou maximum."""
    o1, o2, o3, o5 = s["O1_classification"], s["O2_detection"], s["O3_extraction"], s["O5_temps"]
    return [
        f"{v(o1['rappel'], 2)} ({_intervalle(o1['ic95_rappel_bootstrap'], 2)})",
        f"{v(o2['map50'])} ({_intervalle(o2['ic95_bootstrap_documents'])})",
        f"{v(o3['exactitude'])} ({_intervalle(o3['ic95_bootstrap_documents'])}), {o3['n_champs']} champs",
        f"{v(o5['moyenne_s_par_page'], 2)} s, maximum {v(o5['max_s_par_page'], 2)} s",
    ]


def construire(sortie: Path) -> Path:
    config = charger_configuration()
    r = Rapport()
    r.titre("MNEMIA, axe 1 Données et IA : rapport de la version 1.0")
    r.para(f"Axe 1, Master 1 SDIA, ENSPD, Université de Douala. Rédaction : LINAMOU Guy Aristide. Version du {date_fr(date.today())}.")
    section_objet(r)
    section_corpus(r)
    section_classification(r)
    section_detection(r)
    section_extraction(r)
    section_integration(r, config)
    section_reelles(r)
    section_objectifs(r, config)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    r.ecrire(sortie)
    return sortie


def nombre_de_pages(chemin: Path) -> int:
    from pypdf import PdfReader

    return len(PdfReader(str(chemin)).pages)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--sortie", type=Path, default=SORTIE_V1)
    arguments = analyseur.parse_args()
    sortie = construire(arguments.sortie)
    pages = nombre_de_pages(sortie)
    journal.info("rapport écrit : %s (%d pages)", sortie, pages)
    if pages > PAGES_MAX:
        raise SystemExit(f"le rapport dépasse {PAGES_MAX} pages : {pages}")


if __name__ == "__main__":
    main()
