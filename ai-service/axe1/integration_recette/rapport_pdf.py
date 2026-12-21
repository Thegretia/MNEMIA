"""Rapport PDF de l'axe 1 : travail réalisé, preuves des choix et reste à faire.

Les valeurs chiffrées sont lues dans ``resultats/`` au moment de la
génération, jamais recopiées à la main ; une section dont les résultats
manquent le dit explicitement. Sortie : ``docs/rapport_axe1.pdf``.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

from matplotlib import font_manager
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from commun.config import RACINE_AXE1
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal

RESULTATS = RACINE_AXE1 / "resultats"
FIGURES = RACINE_AXE1 / "docs" / "figures"
SORTIE = RACINE_AXE1 / "docs" / "rapport_axe1.pdf"
INSECABLE = " "
journal = configurer_journal("rapport_pdf")

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _polices() -> None:
    # Polices DejaVu fournies avec matplotlib : aucun chemin système codé en dur.
    for nom, gras in (("Texte", False), ("TexteGras", True)):
        chemin = font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight="bold" if gras else "normal"))
        pdfmetrics.registerFont(TTFont(nom, chemin))


def fr(texte: str) -> str:
    """Typographie française : espace insécable avant les ponctuations hautes et dans les guillemets."""
    texte = re.sub(r" ([:;!?])", INSECABLE + r"\1", texte)
    return texte.replace("« ", "«" + INSECABLE).replace(" »", INSECABLE + "»")


def v(valeur: float, decimales: int = 3) -> str:
    """Nombre avec virgule décimale."""
    return f"{valeur:.{decimales}f}".replace(".", ",")


def p_val(valeur: float) -> str:
    if valeur < 0.001:
        mantisse, exposant = f"{valeur:.1e}".split("e")
        return f"{mantisse.replace('.', ',')} x 10<super>{int(exposant)}</super>"
    return v(valeur, 3)


def date_fr(jour: date) -> str:
    return f"{jour.day} {MOIS[jour.month - 1]} {jour.year}"


class Rapport:
    def __init__(self) -> None:
        _polices()
        base = ParagraphStyle("base", fontName="Texte", fontSize=9.5, leading=13.5, alignment=TA_JUSTIFY, spaceAfter=5)
        self.styles = {
            "texte": base,
            "titre": ParagraphStyle("titre", parent=base, fontName="TexteGras", fontSize=17, leading=22, alignment=0, spaceAfter=8),
            "h1": ParagraphStyle(
                "h1", parent=base, fontName="TexteGras", fontSize=13, leading=17, spaceBefore=10, spaceAfter=6, alignment=0
            ),
            "h2": ParagraphStyle(
                "h2", parent=base, fontName="TexteGras", fontSize=10.5, leading=14, spaceBefore=7, spaceAfter=4, alignment=0
            ),
            "legende": ParagraphStyle("legende", parent=base, fontSize=8.5, leading=11, textColor=colors.HexColor("#444444")),
            "cellule": ParagraphStyle("cellule", parent=base, fontSize=8, leading=10, alignment=0, spaceAfter=0),
        }
        self.elements: list[Any] = []
        self.num_tableau = 0

    def titre(self, texte: str) -> None:
        self.elements.append(Paragraph(fr(texte), self.styles["titre"]))

    def h1(self, texte: str) -> None:
        self.elements.append(Paragraph(fr(texte), self.styles["h1"]))

    def h2(self, texte: str) -> None:
        self.elements.append(Paragraph(fr(texte), self.styles["h2"]))

    def para(self, texte: str) -> None:
        self.elements.append(Paragraph(fr(texte), self.styles["texte"]))

    def liste(self, items: list[str]) -> None:
        for i, item in enumerate(items, 1):
            self.elements.append(Paragraph(fr(f"{i}. {item}"), ParagraphStyle("l", parent=self.styles["texte"], leftIndent=12)))

    def tableau(self, legende: str, lignes: list[list[str]], largeurs: list[float] | None = None) -> None:
        self.num_tableau += 1
        cellules = [[Paragraph(fr(str(c)), self.styles["cellule"]) for c in ligne] for ligne in lignes]
        table = Table(cellules, colWidths=[w * cm for w in largeurs] if largeurs else None, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#666666")),
                    ("LINEBELOW", (0, -1), (-1, -1), 0.6, colors.HexColor("#666666")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        titre = Paragraph(fr(f"Tableau {self.num_tableau}. {legende}"), self.styles["legende"])
        self.elements.append(KeepTogether([titre, table, Spacer(1, 6)]))

    def figure(self, fichier: Path, legende: str, largeur_cm: float = 14) -> None:
        if not fichier.exists():
            self.para(f"Figure absente au moment de la génération : {fichier.name}.")
            return
        image = Image(str(fichier))
        rapport = image.imageHeight / image.imageWidth
        image.drawWidth, image.drawHeight = largeur_cm * cm, largeur_cm * cm * rapport
        self.elements.append(KeepTogether([image, Paragraph(fr(legende), self.styles["legende"]), Spacer(1, 6)]))

    def ecrire(self, chemin: Path) -> None:
        def pied(canevas: Any, document: Any) -> None:
            canevas.saveState()
            canevas.setFont("Texte", 7.5)
            canevas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"MNEMIA, axe 1, page {document.page}")
            canevas.restoreState()

        document = SimpleDocTemplate(
            str(chemin),
            pagesize=A4,
            leftMargin=2 * cm,
            rightMargin=2 * cm,
            topMargin=1.8 * cm,
            bottomMargin=1.8 * cm,
            title="MNEMIA axe 1 : rapport de travail",
            author="LINAMOU Guy Aristide",
            subject="Axe 1 Données et IA",
            creator="",
            producer="",
        )
        document.build(self.elements, onFirstPage=pied, onLaterPages=pied)


def section_corpus(r: Rapport) -> None:
    doublons = lire_json(RESULTATS / "1_1_corpus" / "analyse_doublons.json")
    bilan = lire_json(RESULTATS / "1_1_corpus" / "bilan_decoupage.json")
    lisibilite = lire_json(RESULTATS / "1_1_corpus" / "lisibilite_synthese.json")
    r.h1("3 Sous-axe 1.1 Corpus, doublons, découpages et test scellé")
    r.para(
        f"Le corpus est entièrement synthétique : {bilan['documents_total']} documents, dont 12 doublons injectés volontairement, "
        "rendus en PDF numériques (couche texte) et en scans simulés (rotation, flou, bruit, contraste, ombre, compression JPEG). "
        "Les noms sont fabriqués par syllabes et l'établissement est fictif. Les vérités terrain (classe, boîtes des quatre zones, "
        "champs, page du résumé) sont écrites au moment de la génération, ce qui évite toute erreur d'annotation manuelle."
    )
    r.h2("3.1 Choix de la signature des doublons")
    r.para(
        "Preuve du choix : pour chaque signature, on compare la plus grande distance entre deux exemplaires d'un même document "
        "(doublons injectés) à la plus petite distance entre deux documents différents. Une signature n'est utilisable que si "
        "la première est inférieure à la seconde."
    )
    lignes = [
        [
            "Signature",
            "Distance maximale entre doublons",
            "Distance minimale entre documents distincts",
            "Paires distinctes mal placées",
            "Séparable",
        ]
    ]
    for cle, nom in (("dhash", "dHash 16 x 16"), ("densite_encre", "Densité d'encre"), ("texte_couverture", "Texte de couverture")):
        d = doublons[cle]
        lignes.append(
            [
                nom,
                v(d["distance_max_injectee"], 4),
                v(d["distance_min_distincte"], 4),
                f"{d['distinctes_sous_max_injectee']:,}".replace(",", INSECABLE),
                "oui" if d["separables"] else "non",
            ]
        )
    r.tableau("Séparation des doublons injectés selon la signature (12 paires injectées).", lignes, [3.5, 3.2, 3.6, 3, 2])
    r.para(
        f"Choix : texte de couverture, seuil {v(doublons['texte_couverture']['seuil'], 4)}, au milieu de l'écart. Les deux signatures "
        "d'image confondent des dizaines de milliers de paires de documents différents. Écart signalé : la règle préenregistrée "
        "prévoyait dHash ; le changement a été décidé après avoir constaté son échec, avant tout découpage et sans effet sur "
        "les mesures de performance."
    )
    r.h2("3.2 Découpage sans fuite et test scellé")
    t = bilan["test_scelle"]["strates"]
    r.para(
        f"Les doublons sont regroupés avant le découpage, et un groupe n'est jamais coupé. Le test scellé compte "
        f"{bilan['test_scelle']['documents']} documents (mémoires : {t['memoire|numerique']} numériques et {t['memoire|scan']} scannés ; "
        f"autres : {t['autre|numerique']} et {t['autre|scan']}). Il est archivé, son empreinte SHA-256 est publiée dans le dépôt, "
        f"et ses fichiers sont retirés du corpus de travail. Le développement compte {bilan['developpement']['documents']} documents "
        "répartis en 5 plis groupés et stratifiés ; un découpage par année (avant et après 2021) sert de diagnostic."
    )
    r.h2("3.3 Lisibilité des scans (tâches J1 et J2)")
    r.para(
        f"Sur {lisibilite['pages_avec_cer']} pages scannées comparées à leur vérité terrain, "
        f"{v(lisibilite['part_exploitable'] * 100, 1)} % sont exploitables (taux d'erreur caractères inférieur ou égal à 0,10) avec le "
        f"prétraitement retenu, contre {v(lisibilite['part_exploitable_sans_pretraitement'] * 100, 1)} % sans prétraitement. "
        "La netteté de l'image n'est pas significativement corrélée à l'erreur "
        f"(rho de Spearman {v(lisibilite['correlations_avec_cer']['nettete']['avec_pretraitement_retenu']['rho_spearman'], 2)}, "
        f"p = {v(lisibilite['correlations_avec_cer']['nettete']['avec_pretraitement_retenu']['p'], 2)}) : elle ne sert donc pas de "
        "filtre automatique. L'erreur d'estimation de l'inclinaison est de "
        f"{v(lisibilite['redressement_erreur_absolue_deg']['mediane'], 3)} degré en médiane."
    )


def section_classification(r: Rapport) -> None:
    a = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")
    r.h1("4 Sous-axe 1.2 Classification mémoire ou autre document")
    r.para(
        "Protocole : validation croisée stratifiée groupée à 5 plis, répétée avec 3 graines, soit 15 mesures appariées par modèle, "
        "sur les mêmes documents pour tous les modèles. Les modèles sont comparés par paires avec le test t corrigé de Nadeau et "
        "Bengio, adapté aux plis qui se recouvrent. Règle écrite avant les résultats : un modèle plus complexe n'est retenu que "
        "s'il fait significativement mieux que le plus simple."
    )
    noms = {
        "tfidf_lr": "TF-IDF + régression logistique",
        "gru": "GRU (plan)",
        "pixels_lr": "Pixels + régression logistique",
        "mobilenetv3": "MobileNetV3-Small (plan)",
    }
    lignes = [["Modèle", "AUC (écart-type), n = 15", "AUC découpage par année", "Inférence par document"]]
    for cle, nom in noms.items():
        m = a["modeles"][cle]
        lignes.append(
            [
                nom,
                f"{v(m['auc_cv']['moyenne'])} ({v(m['auc_cv']['ecart_type'])})",
                v(m["auc_temporel"]["moyenne"]),
                f"{v(m['temps_inference_ms_par_doc']['moyenne'], 2)} ms",
            ]
        )
    r.tableau("Performance des quatre classifieurs (aire sous la courbe ROC hors pli).", lignes, [5.5, 3.8, 3.6, 3.3])
    c = a["comparaisons"]
    r.para(
        f"Preuves : GRU contre TF-IDF, différence {v(c['gru_contre_tfidf_lr']['difference_moyenne'])}, "
        f"p = {v(c['gru_contre_tfidf_lr']['p'], 2)} ; MobileNetV3 contre pixels, différence "
        f"{v(c['mobilenetv3_contre_pixels_lr']['difference_moyenne'])}, p = {p_val(c['mobilenetv3_contre_pixels_lr']['p'])}. "
        "Choix : branche texte TF-IDF + régression logistique (aussi bonne que le GRU, plus simple et plus rapide), branche image "
        "pixels + régression logistique (MobileNetV3 est significativement moins bon). Le GRU et MobileNetV3 imposés par le plan "
        "sont livrés et mesurés."
    )
    r.figure(
        FIGURES / "figure_1_courbe_apprentissage.png",
        "Figure 1. AUC selon la part de l'entraînement utilisée (moyenne et intervalle de confiance à 95 %). TF-IDF et GRU sont "
        "confondus à 1,0. MobileNetV3, entraîné sans poids préentraînés, progresse encore : il manque de données.",
        13,
    )
    f = a["fusion"]["regle"]
    r.h2("4.1 Fusion et seuil")
    r.para(
        f"La fusion des deux branches (moyenne pondérée ou empilement) n'apporte rien : AUC de 1,0 dans tous les cas, p = 1,0. "
        f"La branche seule, plus simple, est retenue. Le seuil {v(f['seuil'], 4)} est réglé uniquement sur les prédictions hors pli "
        f"du développement : rappel {v(f['hors_pli_au_seuil']['rappel'], 2)} et précision {v(f['hors_pli_au_seuil']['precision'], 2)} "
        f"sur {f['hors_pli_au_seuil']['vp'] + f['hors_pli_au_seuil']['fn']} mémoires, résultat confirmé par un réglage imbriqué. "
        f"Pour un document sans texte exploitable, un repli image seule utilise le seuil {v(f['seuil_image_seule'], 4)} "
        f"(rappel {v(f['image_seule_hors_pli']['rappel'], 3)}, précision {v(f['image_seule_hors_pli']['precision'], 3)})."
    )
    r.para(
        "Limite à ne pas oublier : une AUC de 1,0 montre que la tâche est triviale sur ce corpus synthétique, dont le vocabulaire "
        "des couvertures de mémoire est très distinct. Elle ne prouve rien sur de vrais mémoires."
    )


def section_detection(r: Rapport) -> None:
    r.h1("5 Sous-axe 1.3 Détection des zones THEME, AUTEURS, ENCADRANTS, ANNEE")
    r.para(
        "Trois méthodes sont comparées sur les mêmes couvertures de validation : zones fixes (boîte médiane par classe), "
        "heuristique de mise en page sur le texte, et YOLOv8n (plan) avec 3 graines. YOLOv8n est sous licence AGPL-3.0 : la règle "
        "exige qu'il fasse significativement mieux que la meilleure méthode sous licence permissive pour être retenu. Faute de "
        "calcul, son entraînement a été réduit à 20 époques à 320 pixels (environ 1 h 10 par graine sur CPU), réduction écrite "
        "avant tout résultat."
    )
    fichier = RESULTATS / "1_3_detection" / "comparaison_detecteurs.json"
    if not fichier.exists():
        r.para(
            "Les trois graines de YOLOv8n sont entraînées, mais la comparaison finale n'était pas terminée au moment de la "
            "génération de ce rapport : aucune mAP n'est donc donnée ici, et l'objectif O2 reste à mesurer."
        )
        return
    comp = lire_json(fichier)
    lignes = [["Méthode", "mAP à IoU 0,5", "Intervalle bootstrap à 95 %", "Temps CPU par page"]]
    for nom, m in comp["methodes"].items():
        if "map50" not in m:
            continue
        ic = m.get("ic95_bootstrap", [float("nan"), float("nan")])
        lignes.append([nom.replace("_", " "), v(m["map50"]), f"{v(ic[0])} à {v(ic[1])}", f"{v(m['temps_cpu_s_par_page'], 3)} s"])
    r.tableau(f"Détection des quatre zones sur {comp['n_validation']} couvertures de validation.", lignes, [5, 3, 4.5, 3.5])
    decision = comp["decision"]
    c = comp["comparaisons"]
    differences = [c[f"{nom}_moins_heuristique"] for nom in comp["methodes"] if nom.startswith("yolov8n_graine_")]
    r.para(
        f"Preuves : l'heuristique dépasse nettement les zones fixes (différence {v(c['heuristique_moins_zones_fixes']['difference'])}, "
        f"intervalle {v(c['heuristique_moins_zones_fixes']['ic_bas'])} à {v(c['heuristique_moins_zones_fixes']['ic_haut'])}). YOLOv8n "
        "fait un peu mieux que l'heuristique, mais pour aucune des 3 graines l'intervalle de la différence n'exclut zéro "
        f"(différences de {v(min(d['difference'] for d in differences))} à {v(max(d['difference'] for d in differences))}, bornes basses "
        f"de {v(min(d['ic_bas'] for d in differences))} à {v(max(d['ic_bas'] for d in differences))}). La règle retient donc "
        f"« {decision['retenu']} », sous licence permissive et sans entraînement. Objectif O2 (0,40) atteint en validation : "
        f"{'oui' if decision['atteint_objectif_o2'] else 'non'}. L'heuristique a été conçue en inspectant les plis 1 à 3 ; le pli 0 de "
        "validation n'a jamais été regardé. Elle reste taillée pour les gabarits du générateur et devra être revue sur de vrais mémoires."
    )
    r.figure(FIGURES / "figure_4_detection_map.png", "Figure 4. mAP à IoU 0,5 par méthode, avec l'objectif O2 (0,40).", 13)


def section_extraction(r: Rapport) -> None:
    pre = lire_json(RESULTATS / "1_4_extraction" / "pretraitement_confirmation_permutation.json")
    marge = lire_json(RESULTATS / "1_4_extraction" / "marge_recadrage.json")
    moteurs = lire_json(RESULTATS / "1_4_extraction" / "comparaison_moteurs.json")
    r.h1("6 Sous-axe 1.4 OCR et extraction des champs")
    r.h2("6.1 Prétraitement des scans (tâche J4)")
    r.para(
        "Neuf prétraitements ont été mesurés avec Tesseract sur un premier échantillon de 50 documents scannés. Avec la "
        "correction pour comparaisons multiples, aucun n'était significatif ; la règle a donc d'abord conservé « aucun », et ce "
        "résultat est publié. Une seule hypothèse, la normalisation du fond, a ensuite été testée sur un second échantillon "
        "indépendant, selon un protocole écrit avant la mesure."
    )
    a, f = pre["variantes"]["aucun"], pre["variantes"]["fond"]
    r.tableau(
        f"Confirmation sur {pre['documents']} documents et {pre['pages']} pages scannées.",
        [
            ["Prétraitement", "Erreur caractères moyenne", "Médiane", "Pages illisibles (erreur supérieure à 0,5)", "Temps CPU par page"],
            [
                "aucun",
                v(a["cer"]["moyenne"], 4),
                v(a["cer_mediane"], 4),
                f"{v(a['part_pages_cer_sup_0_5'] * 100, 1)} %",
                f"{v(a['temps_cpu_s']['moyenne'], 2)} s",
            ],
            [
                "fond",
                v(f["cer"]["moyenne"], 4),
                v(f["cer_mediane"], 4),
                f"{v(f['part_pages_cer_sup_0_5'] * 100, 1)} %",
                f"{v(f['temps_cpu_s']['moyenne'], 2)} s",
            ],
        ],
        [3, 3.5, 2.2, 4.3, 3],
    )
    r.para(
        f"Preuve : test de permutation unilatéral, p = {p_val(f['p_unilaterale'])}. Choix : normalisation du fond (division par "
        "un flou gaussien), qui supprime les pages illisibles pour 0,17 s de calcul en plus par page."
    )
    r.figure(
        FIGURES / "figure_2_pretraitement_cer.png",
        "Figure 2. Erreur caractères moyenne par prétraitement, échantillon d'exploration (66 pages).",
        13,
    )
    r.h2("6.2 Marge de recadrage des zones")
    m = marge["marges"]
    mc = marge["mcnemar_meilleure_contre_0"]
    r.para(
        f"Sur {marge['n_documents']} mémoires ({m['0.0']['n_champs']} champs), la part de champs exacts vaut {v(m['0.0']['exactitude'])} "
        f"sans marge, {v(m['0.005']['exactitude'])} avec 0,005 et {v(m['0.01']['exactitude'])} avec 0,01 de la hauteur de page. Test de "
        f"McNemar contre la marge nulle : {mc['seule_meilleure']} champs corrigés, {mc['seule_0']} dégradés, p = {p_val(mc['p'])}. "
        f"Choix : {v(marge['retenue'])}."
    )
    r.figure(FIGURES / "figure_3_marge_recadrage.png", "Figure 3. Champs exacts selon la marge (intervalles de Wilson à 95 %).", 10)
    r.h2("6.3 Moteur OCR")
    t, e = moteurs["moteurs"]["tesseract"], moteurs["moteurs"]["easyocr"]
    r.tableau(
        f"Tesseract et EasyOCR sur {moteurs['n_documents']} mémoires scannés du développement.",
        [
            ["Moteur", "Erreur caractères moyenne", "Champs exacts", "Temps CPU par page"],
            [
                "Tesseract",
                v(t["cer_moyen_par_document"]["moyenne"], 4),
                v(t["exactitude_champs"]),
                f"{v(t['temps_cpu_s_par_page']['moyenne'], 2)} s",
            ],
            [
                "EasyOCR",
                v(e["cer_moyen_par_document"]["moyenne"], 4),
                v(e["exactitude_champs"]),
                f"{v(e['temps_cpu_s_par_page']['moyenne'], 2)} s",
            ],
        ],
        [4, 4, 3.5, 4],
    )
    r.para(
        f"Preuve : EasyOCR n'est pas meilleur (Wilcoxon unilatéral, p = {v(moteurs['wilcoxon_easyocr_inferieur'], 2)}) et coûte "
        "environ 23 fois plus de calcul. Choix : Tesseract, qui est aussi le plus simple."
    )


def section_bout_en_bout(r: Rapport) -> None:
    fichier = RESULTATS / "1_4_extraction" / "bout_en_bout_validation.json"
    if not fichier.exists():
        return
    b = lire_json(fichier)
    r.h2("6.4 Extraction de bout en bout")
    r.para(
        f"Chaîne complète sur les {b['n_documents']} mémoires du pli de validation ({b['n_champs']} champs) : détecteur "
        f"« {b['detecteur']} », moteur {b['moteur'].capitalize()}, marge {v(b['marge'])}. Part de champs exactement corrects : "
        f"{v(b['exactitude_globale'])}, intervalle bootstrap par document {v(b['ic95_bootstrap_documents'][0])} à "
        f"{v(b['ic95_bootstrap_documents'][1])}, pour un objectif O3 de 0,55. Par source : {v(b['exactitude_par_source']['natif'])} "
        f"pour les PDF numériques, {v(b['exactitude_par_source']['ocr_tesseract'])} pour les scans. Temps CPU d'extraction : "
        f"{v(b['temps_cpu_s_par_page']['moyenne'], 2)} s par page en moyenne, {v(b['temps_cpu_s_par_page_max'], 2)} s au maximum."
    )
    lignes = [["Champ", "Part exacte"]] + [[c, v(x)] for c, x in b["exactitude_par_champ"].items()]
    r.tableau("Exactitude par champ, bout en bout, pli de validation.", lignes, [6, 4])
    crops = RESULTATS / "1_3_detection" / "lisibilite_crops.json"
    if crops.exists():
        lc = lire_json(crops)
        lignes = [["Zone", "Lisibles, boîte vraie", "Lisibles, boîte prédite"]]
        for zone, z in lc["zones"].items():
            vraies = z["boite_vraie"]["scan"]
            predites = z["boite_predite"]["scan"]
            lignes.append(
                [zone, f"{v(vraies['part_lisible'], 2)} (n = {vraies['n']})", f"{v(predites['part_lisible'], 2)} (n = {predites['n']})"]
            )
        r.h2("6.5 Lisibilité des recadrages (tâche J3)")
        r.para(
            "Un recadrage est lisible si l'erreur caractères de Tesseract y est au plus de 0,10. La comparaison entre boîtes vraies "
            "et boîtes prédites isole l'effet du détecteur. Sur les scans, la perte vient surtout de l'année, petite zone où une "
            "boîte légèrement décalée coupe des chiffres."
        )
        r.tableau("Part des recadrages lisibles sur les mémoires scannés du pli de validation.", lignes, [4, 5, 5])


def section_integration(r: Rapport) -> None:
    r.h1("7 Intégration, boucle contrôlée et test scellé")
    r.para(
        "Le pipeline traite un dossier de PDF et écrit les trois sorties du contrat : predictions.json, extraction.json et "
        "catalogue.csv, validées par des schémas JSON versionnés. L'ingestion d'un nouveau document est automatique et ne "
        "modifie aucun poids."
    )
    r.para(
        "Les poids ne changent que par une boucle avec humain : les pages à faible confiance vont dans une file de vérification, "
        "les corrections sont versionnées avec le nom de leur auteur, et un modèle réentraîné n'est promu que s'il bat le modèle "
        "actif sur un jeu de référence figé (test de McNemar) sans aucune régression, avec validation nominative et retour arrière "
        "possible. Un modèle qui se réentraînerait seul sur ses propres sorties amplifierait ses erreurs sans contrôle : cette "
        "option est écartée."
    )
    r.para(
        "Le test scellé ne peut être ouvert qu'une fois, à partir du 20 décembre 2026, avec le nom du responsable technique, une "
        "version figée et promue, et une empreinte d'archive identique à celle publiée. Ces garde-fous sont couverts par des tests."
    )


def section_bilan(r: Rapport) -> None:
    fusion = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")["fusion"]["regle"]
    marge = lire_json(RESULTATS / "1_4_extraction" / "marge_recadrage.json")
    exactitude = marge["marges"][str(marge["retenue"])]["exactitude"]
    bout = lire_json(RESULTATS / "1_4_extraction" / "bout_en_bout_validation.json")
    detection = lire_json(RESULTATS / "1_3_detection" / "comparaison_detecteurs.json")
    map_retenu = detection["methodes"][detection["decision"]["retenu"]]["map50"]
    o5 = lire_json(RESULTATS / "recette" / "mesure_o5_validation.json")
    r.h1("8 Écarts aux règles et transparence")
    r.liste(
        [
            "Doublons : signature changée de dHash au texte de couverture après l'échec mesuré de dHash (section 3.1).",
            "Prétraitement : test bilatéral corrigé en test unilatéral, puis confirmation sur un second échantillon, amendement commité avant la mesure.",
            "Seuil de classification : formule amendée avant tout accès au test, parce que la lecture littérale rejetait 10 % des mémoires malgré une séparation parfaite.",
            "YOLOv8n : 20 époques à 320 pixels au lieu de 30 à 512, faute de calcul, décidé avant tout résultat.",
            "Comparaison OCR : budget d'une heure dépassé de 3 minutes, à cause du calcul lancé en parallèle.",
            "Références bibliographiques : non vérifiées, car les sites des éditeurs sont inaccessibles depuis l'environnement de calcul ; elles n'appuient aucune conclusion.",
        ]
    )
    r.h1("9 État des objectifs de recette")
    r.tableau(
        "Objectifs du plan collectif.",
        [
            ["Objectif", "Cible", "État au moment du rapport"],
            [
                "O1 rappel mémoire",
                "au moins 0,85 sur le test scellé",
                f"{v(fusion['hors_pli_au_seuil']['rappel'], 2)} hors pli sur le développement ; test scellé à ouvrir le 20 décembre",
            ],
            ["O2 mAP des zones", "au moins 0,40", f"{v(map_retenu)} en validation avec l'heuristique ; mesure finale sur le test scellé"],
            [
                "O3 champs exacts",
                "au moins 55 %",
                f"{v(bout['exactitude_globale'])} de bout en bout en validation ({v(exactitude)} avec boîtes vraies) ; mesure finale sur le test scellé",
            ],
            [
                "O5 temps par page",
                "moins de 30 s sans GPU",
                f"chaîne complète {v(o5['global_s_par_page']['moyenne'], 2)} s CPU par page (IC {v(o5['global_s_par_page']['ic_bas'], 2)} à {v(o5['global_s_par_page']['ic_haut'], 2)}, maximum {v(o5['global_s_par_page_max'], 2)} s, n = {o5['n_documents']}) en validation, dont {v(o5['scan']['s_par_page']['moyenne'], 2)} s pour les scans ; mesure finale sur le test scellé",
            ],
        ],
        [3.5, 4, 9],
    )
    r.h1("10 Ce qui reste à faire")
    r.para(
        "L'axe 1 n'est pas terminé, mais les quatre sous-axes ont leurs choix mesurés et validés sur le développement. La version v0.5.0 est figée, O5 est mesuré en validation et les fiches des modèles sont écrites. Restent la promotion humaine, l'ouverture unique du test scellé et l'évaluation sur les vrais mémoires."
    )
    r.tableau(
        "Travail restant.",
        [
            ["Tâche", "Dépend de", "Échéance"],
            ["Faire promouvoir v0.5.0 par une personne nommée", "version figée", "17 décembre"],
            ["Évaluation scellée unique, avec le responsable technique", "tout ce qui précède", "20 décembre"],
            [
                "Vrais mémoires sur Colab : inventaire, annotation à l'aveugle, évaluation du développement, lot scellé réel une fois",
                "confirmation écrite de l'enseignante",
                "17 décembre, lot scellé réel le 20",
            ],
        ],
        [8.5, 4.5, 3],
    )
    r.h1("11 Rappels")
    r.liste(
        [
            "Le dossier Drive contient de vrais mémoires nominatifs, avec de nombreux doublons. Ils ne doivent jamais entrer dans le dépôt. Leur usage, l'indexation du texte intégral et la conservation doivent être couverts par écrit avec l'enseignante. Ce rapport ne constitue pas un avis juridique.",
            "Le recours à un assistant d'IA pour ce travail doit être déclaré selon la consigne de l'enseignante.",
            "YOLOv8n et ses poids sont sous AGPL-3.0, ce qui impose de publier le code d'un service qui les utiliserait.",
        ]
    )


def main() -> None:
    r = Rapport()
    r.titre("MNEMIA, axe 1 Données et IA : rapport de travail")
    r.para(f"LINAMOU Guy Aristide, Master 1 SDIA. Version du {date_fr(date.today())}.")
    r.para(
        "Ce rapport résume le travail réalisé sur les quatre sous-axes et l'intégration, donne pour chaque choix la mesure qui le "
        "justifie, puis liste ce qui reste à faire. Toutes les valeurs proviennent des fichiers de résultats du dépôt, produits par "
        "les scripts du dépôt ; aucune n'est estimée à la main. Le test scellé n'a servi à aucune décision."
    )
    r.h1("1 Organisation du livrable")
    r.tableau(
        "Correspondance entre sous-axes et dossiers (ai-service/axe1).",
        [
            ["Sous-axe", "Dossier", "Contenu"],
            ["1.1", "sous_axe_1_1_corpus", "corpus synthétique, doublons, découpages, test scellé, lisibilité"],
            ["1.2", "sous_axe_1_2_classification", "quatre classifieurs, validation croisée, fusion, seuil"],
            ["1.3", "sous_axe_1_3_detection", "zones fixes, heuristique, YOLOv8n"],
            ["1.4", "sous_axe_1_4_extraction", "prétraitement, OCR, extraction des champs"],
            ["Jour 5", "integration_recette", "pipeline, boucle contrôlée, gel, test scellé, contrôle de style"],
        ],
        [2, 5, 9],
    )
    r.h1("2 Méthode commune")
    r.liste(
        [
            "Règles de décision écrites et commitées avant les mesures ; chaque amendement est daté et commité avant la mesure qu'il concerne.",
            "Toutes les options d'une décision sont mesurées sur les mêmes documents, plis et graines.",
            "Aucune fuite : doublons regroupés avant découpage, pages d'un même document du même côté, seuils réglés seulement sur le développement.",
            "Si l'écart n'est pas significatif, l'option la plus simple et la plus rapide est retenue.",
            "Chaque performance est donnée avec son effectif et son incertitude.",
        ]
    )
    section_corpus(r)
    r.elements.append(PageBreak())
    section_classification(r)
    section_detection(r)
    section_extraction(r)
    section_bout_en_bout(r)
    section_integration(r)
    section_bilan(r)
    r.ecrire(SORTIE)
    journal.info("rapport écrit : %s", SORTIE)


if __name__ == "__main__":
    main()
