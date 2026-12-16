# Axe 1 de MNEMIA : données et IA

Travail de l'axe 1 pour le sprint du 16 au 20 décembre 2026 : corpus synthétique, classification des documents, détection des zones de couverture, OCR et extraction, intégration et recette. Toutes les données sont synthétiques ; aucun document du corpus ni aucune donnée nominative n'est versionné.

Responsable de cette livraison : LINAMOU Guy Aristide, axe 1.

## 1 Organisation par sous-axe

| Sous-axe du plan | Dossier | Contenu |
|---|---|---|
| `1.1` Corpus, annotations, découpages, test scellé | `sous_axe_1_1_corpus/` | génération des PDF numériques et des scans simulés, vérité terrain, détection des doublons, découpage groupé, scellement, lisibilité des scans |
| `1.2` Classification MobileNetV3 + GRU et fusion | `sous_axe_1_2_classification/` | quatre modèles, validation croisée répétée, courbe d'apprentissage, découpage temporel, fusion, seuil, entraînement final |
| `1.3` Détection des zones THEME, AUTEURS, ENCADRANTS, ANNEE | `sous_axe_1_3_detection/` | zones fixes, heuristique de mise en page, YOLOv8n, comparaison, lisibilité des recadrages |
| `1.4` OCR et extraction | `sous_axe_1_4_extraction/` | Tesseract et EasyOCR, prétraitement, normalisation des champs, `extraction.json` et `catalogue.csv` |
| Jour 5 Intégration et recette | `integration_recette/` | pipeline de bout en bout, mesure du temps CPU (O5), gel de version, évaluation scellée, boucle d'apprentissage contrôlée, contrôle de style |
| Socle commun | `commun/` | configuration, graines, hachage, contrats JSON, métriques, statistiques, prétraitement d'image |
| Contrats de données | `contrats/` | schémas de `documents.json`, `annotations.json`, `predictions.json`, `extraction.json` et contrat de `catalogue.csv` |
| Résultats mesurés | `resultats/` | un dossier par sous-axe et `recette/` ; uniquement des agrégats et des prédictions sur données synthétiques |
| Documentation | `docs/` | règles de décision préenregistrées, journal de décisions, fiches de modèles, fiche de données, licences, sources, plan d'évaluation scellée, feuille de route, rapport |
| Tests | `tests/` | au moins un test par module |

## 2 Installation

Python `3.12` ou plus récent, Tesseract 5 avec le paquet de langue française.

```bash
python -m venv .venv
```

```bash
.venv/bin/pip install -r ai-service/axe1/requirements.txt
```

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-fra
```

Les données sont écrites hors du dépôt, dans le dossier désigné par `MNEMIA_AXE1_DONNEES` (par défaut `data/axe1` à la racine du dépôt, exclu de Git). Toutes les commandes suivantes se lancent depuis `ai-service/axe1`.

## 3 Reproduction, dans l'ordre

| Étape | Commande | Durée mesurée sur 4 cœurs CPU |
|---|---|---|
| Corpus, doublons, scellement | `python -m sous_axe_1_1_corpus.construire_corpus`, `python -m sous_axe_1_1_corpus.analyse_doublons`, `python -m sous_axe_1_1_corpus.doublons --seuil 0.0482`, puis `python -m sous_axe_1_1_corpus.decoupage` | 3 min 22 s pour la génération |
| Prétraitement OCR | `python -m sous_axe_1_4_extraction.experience_pretraitement --echantillon exploration`, puis `--echantillon confirmation` | voir le journal |
| Lisibilité des scans | `python -m sous_axe_1_1_corpus.lisibilite` | voir le journal |
| Classification | `python -m sous_axe_1_2_classification.experiences --protocoles cv courbe temporel`, puis `python -m sous_axe_1_2_classification.analyse` | 17 min 56 s pour la validation croisée |
| Marge et moteurs OCR | `python -m sous_axe_1_4_extraction.experiences_extraction marge`, puis `moteurs` | voir le journal |
| Détection | `python -m sous_axe_1_3_detection.experiences_detection` | voir le journal |
| Extraction de bout en bout | `python -m sous_axe_1_4_extraction.experiences_extraction bout_en_bout --detecteur <retenu>` | voir le journal |
| Entraînement final et gel | `python -m sous_axe_1_2_classification.entrainer_final --version v0.5.0`, puis `python -m integration_recette.figer_version --version v0.5.0` | voir le journal |
| Promotion humaine | `python -m integration_recette.boucle_controlee.gerer_registre promouvoir-initiale --version v0.5.0 --valide-par "Nom"` | sans objet |
| Mesure O5 | `python -m integration_recette.mesure_temps_cpu --version v0.5.0` | voir le journal |
| Vrais mémoires (Colab) | `notebooks/colab_donnees_reelles.ipynb`, protocole dans `docs/protocole_donnees_reelles.md` | agrégats anonymes seulement |
| Évaluation scellée, le 20 décembre 2026 seulement | voir `docs/plan_evaluation_scellee.md` | sans objet |

Pipeline sur des PDF quelconques :

```bash
python -m integration_recette.pipeline --entree dossier_pdf --sortie dossier_sorties
```

## 4 Qualité

```bash
ruff check . && ruff format --check . && mypy . && pytest -q
```

```bash
python -m integration_recette.controle_style .
```

## 5 Points de vigilance

1. Les règles de décision sont écrites dans `docs/regles_decision.md` avant les mesures ; leurs amendements sont datés et commités avant les mesures qu'ils concernent. L'historique Git en fait foi.
2. Le test scellé n'a servi à aucune décision. Il s'ouvre une seule fois, le 20 décembre 2026, avec l'autorisation du responsable technique.
3. Les résultats sur ce corpus synthétique ne garantissent rien sur des mémoires réels.
4. YOLOv8n et ses poids sont sous AGPL-3.0 (voir `docs/licences.md`).
5. Le recours à un assistant d'IA pour ce travail doit être déclaré selon la consigne de l'enseignante.
