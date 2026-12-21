# Démonstration de 10 minutes de l'axe 1

Objectif : montrer, depuis un clone neuf, la chaîne complète sur des PDF jamais vus, ses erreurs, et la manière dont chaque choix est justifié. Toutes les commandes se lancent depuis `ai-service/axe1`, environnement installé (`python -m pip install -r requirements.txt`, Tesseract avec les langues `fra` et `osd`).

Préparation, avant la séance (2 minutes, hors chronomètre) :

```bash
python -m integration_recette.jeu_demonstration --sortie demo/pdf --nombre 10
python -c "from pathlib import Path; from pypdf import PdfReader, PdfWriter; s=Path('demo/pdf/MNM-300003.pdf'); w=PdfWriter(); [w.add_page(p.rotate(90)) for p in PdfReader(str(s)).pages]; w.write('demo/pdf/MNM-300003_tourne.pdf'); s.unlink()"
```

La seconde commande tourne de 90 degrés un mémoire scanné, comme les pages tournées observées dans les vrais mémoires.

## Déroulé

| Temps | Étape | Ce qui est montré |
|---|---|---|
| 0:00 à 1:00 | Le problème | Un dossier de PDF mélangés (mémoires et autres documents, numériques et scannés) ; la sortie attendue est catalogue.csv selon le contrat gelé (`contrats/`). |
| 1:00 à 3:00 | Commande unique | `python -m integration_recette.pipeline --entree demo/pdf --sortie demo/sorties`. Le journal affiche la version publiée vérifiée par empreinte, la remise à l'endroit de MNM-300003 (« rotations [270, 270] »), puis un temps CPU par document. |
| 3:00 à 4:30 | Les sorties | Ouvrir `demo/sorties/catalogue.csv` (une ligne par mémoire), puis une entrée de `predictions.json` (scores texte et image, seuil, boîtes des quatre zones) et de `extraction.json` (valeur, texte brut, confiance). |
| 4:30 à 6:00 | Les erreurs | `python -m integration_recette.comparer_demonstration --verite demo/pdf --sorties demo/sorties`. Chaque document affiche le label attendu et prédit et les champs faux. On commente une erreur réelle plutôt que de la cacher. |
| 6:00 à 8:00 | Les preuves des choix | `docs/rapport_axe1_v1.pdf` : tableau des classifieurs (15 AUC appariées, test de Nadeau et Bengio), détection (YOLOv8n non retenu, licence AGPL-3.0 et écart non significatif), règle 10 et entrée D17 pour la remise à l'endroit, avec l'amendement commité avant la confirmation. |
| 8:00 à 9:00 | Apprentissage contrôlé | Ajouter un PDF au dossier et relancer : aucun poids ne change. Un changement de poids passe par la file de vérification, un réentraînement par script et une promotion humaine (`integration_recette/boucle_controlee`). |
| 9:00 à 10:00 | Vrais mémoires et suite | Section 7 du rapport : effectifs, OCR des photos de couvertures et temps, sans aucune donnée nominative. Restent l'ouverture unique du test scellé et l'évaluation sur le lot scellé réel. |

## Résultat de la répétition du 19 décembre 2026

Même jeu (graine 20261220, 10 PDF, MNM-300003 tourné), sur 4 processeurs logiques sans GPU :

| Option de v1.0 | Labels corrects | Champs exacts des mémoires | Durée de la commande |
|---|---|---|---|
| Paire du plan (GRU et MobileNetV3 en transfert) | 10 sur 10 | 17 sur 20 | 41 s |
| Paire de la règle (TF-IDF et pixels) | 10 sur 10 | 17 sur 20 | 18 s |

Les trois champs faux sont les mêmes pour les deux options, car l'extraction ne dépend pas du classifieur : l'année de MNM-300007 (scan), laissée vide, et le thème et l'auteur de MNM-300009 (PDF numérique), dont la fin du thème est lue comme un auteur. La durée comprend le chargement des modèles, plus long pour la paire du plan.

## Sur Colab

```python
!apt-get -qq install -y tesseract-ocr tesseract-ocr-fra
%cd /content/MNEMIA/ai-service/axe1
!pip -q install -r requirements.txt
```

Puis les mêmes commandes, précédées de `!`.
