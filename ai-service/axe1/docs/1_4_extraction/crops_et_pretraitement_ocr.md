# Crops et prétraitement pour l'OCR ciblé

Sous-axe `1.4`, tâche du jour 4 : « Vérifier la découpe des zones visuelles et le prétraitement d'image pour OCR ciblé ».
Ce document rassemble les décisions déjà prises, leurs chiffres et leurs sources. Il ne contient aucune mesure nouvelle.

## 1. Découpe d'une zone

Code : `extraire_ocr` dans `sous_axe_1_4_extraction/extraire.py`.

1. Les boîtes du détecteur (`x0, y0, x1, y1`) sont exprimées en pixels de la page rendue à 150 dpi (`dpi_rendu`).
2. La couverture est rendue à 200 dpi pour l'OCR (`dpi_ocr`). Les coordonnées sont multipliées par 200 / 150.
3. Une marge de 0,005 fois la hauteur de la page est ajoutée de chaque côté.
4. Le crop est ramené dans la page : les bornes sont écrêtées à 0 et à la largeur ou la hauteur.
5. Un crop de moins de 5 pixels dans une direction est ignoré : le champ reste vide (règle RG06).
6. Le crop reçoit le prétraitement retenu, puis Tesseract le lit. Le texte brut est conservé à côté de la valeur normalisée.

Une zone non détectée, un crop trop petit ou une lecture vide laissent le champ vide. Rien n'est inventé.

## 2. Marge de recadrage

Source : `resultats/1_4_extraction/marge_recadrage.json`, 226 documents, 904 champs.

| Marge (part de la hauteur de page) | Exactitude des champs |
|---|---|
| 0 | 0,925 |
| **0,005** (retenue) | **0,979** |
| 0,01 | 0,952 |

Le test de McNemar compare 0,005 à 0 : 56 champs corrects seulement avec 0,005, 7 seulement sans marge, p = 1,4e-10.

## 3. Prétraitement retenu : `fond`

Source : `resultats/1_4_extraction/pretraitement_decision.json` et `pretraitement_confirmation_permutation.json`,
67 pages de 50 documents. Règle de décision : `docs/regles_decision.md`, section 3, amendement du 16 décembre 2026.

| Variante | CER moyen | CER médian | Pages avec CER > 0,5 | Temps CPU moyen par page |
|---|---|---|---|---|
| `aucun` | 0,213 | 0,0031 | 7,5 % | 0,31 s |
| `otsu` | 0,247 | 0,0061 | 7,5 % | 0,03 s |
| **`fond`** (retenue) | **0,0157** | 0,0029 | 0 % | 0,48 s |

`fond` divise l'image par le fond estimé (flou gaussien large, `normaliser_fond` dans `commun/pretraitement_image.py`).
Il supprime les ombres et la dérive de lumière des scans. L'écart avec `aucun` est significatif (p de Holm = 0,0058).
Les médianes sont voisines (0,0031 contre 0,0029) : ce qui change, c'est la disparition des pages ratées (7,5 % des pages avec un CER supérieur à 0,5, contre 0 %).
Le surcoût est de 0,17 s par page, très loin de la limite de 30 s par page (objectif O5).

La même fonction sert de variante `fond` pour YOLOv8n (`sous_axe_1_3_detection/pretraitement_yolo.py`), mais les deux choix sont indépendants :
celui de l'OCR est décidé ici, celui de la détection reste à mesurer.

## 4. Lisibilité des crops

Source : `resultats/1_3_detection/lisibilite_crops.json`, 45 mémoires de validation (27 PDF numériques, 18 scans).
Chaque zone est lue deux fois, avec la boîte vraie puis avec la boîte du détecteur, par Tesseract (`fra`, `psm` 6), avec le prétraitement `fond`.
Un crop est lisible si son CER est au plus 0,10. L'écart entre les deux boîtes mesure ce que la détection coûte à l'OCR.
**Le détecteur évalué est l'heuristique de mise en page.** YOLOv8n n'a pas encore été mesuré sur ce critère.

| Zone | Type de PDF | CER boîte vraie | CER boîte prédite | Lisible, boîte vraie | Lisible, boîte prédite |
|---|---|---|---|---|---|
| `THEME` | numérique | 0,000 | 0,023 | 100 % | 96,3 % |
| `THEME` | scan | 0,002 | 0,002 | 100 % | 100 % |
| `AUTEURS` | numérique | 0,005 | 0,041 | 100 % | 96,3 % |
| `AUTEURS` | scan | 0,000 | 0,000 | 100 % | 100 % |
| `ENCADRANTS` | numérique | 0,000 | 0,000 | 100 % | 100 % |
| `ENCADRANTS` | scan | 0,020 | 0,035 | 94,4 % | 94,4 % |
| `ANNEE` | numérique | 0,000 | 0,000 | 100 % | 100 % |
| `ANNEE` | scan | 0,000 | **0,111** | 100 % | **88,9 %** |

Lecture :

- Avec la boîte vraie, toutes les zones sont lisibles, sauf `ENCADRANTS` en scan (17 crops sur 18).
- La détection coûte peu, sauf pour **`ANNEE` en scan** : 16 crops lisibles sur 18, CER 0,111 avec un intervalle de confiance à 95 % de 0 à 0,278.
  C'est le point faible. Les deux crops concernés sont à examiner un par un.
- Dans cette mesure, les scans ne sont pas moins lisibles que les PDF numériques (rendu synthétique propre).

## 5. Cas limites et tests

Les cas suivants sont couverts par `tests/test_ocr_crops.py` (branche `axe1/1.4-tchatchouang-tests-crops`, auteure Aelle Tchatchouang) :
crop correct, boîte qui dépasse un bord, boîte trop petite ou nulle, boîte entièrement hors page, OCR vide,
aucune zone détectée (les cinq champs restent vides), une seule zone détectée, document d'une page sans résumé, texte brut conservé,
deux boîtes d'une même classe (la dernière écrase la première), classe inconnue sans interruption de l'extraction.
Vérifier que ce fichier est fusionné dans `axe1/integration` avant la recette.

## 6. Limites

- Le corpus est synthétique : les pages sont propres, les polices régulières. Les chiffres de lisibilité seront moins bons sur des scans réels.
- La validation compte 45 mémoires, donc 16 à 27 crops par cellule du tableau de la section 4. Les intervalles de confiance sont larges.
- Le prétraitement a été choisi sur des pages entières (67 pages). Il n'a pas été confirmé crop par crop.
- La lisibilité n'est mesurée que pour l'heuristique. Le détecteur retenu pour la livraison peut être YOLOv8n ou le repli : la mesure est à refaire avec lui.

## 7. Reproduire

Depuis `ai-service/axe1`, avec Tesseract 5 (langues `fra`, `eng`, `osd`) dans le PATH et le corpus désigné par `MNEMIA_AXE1_DONNEES` :

```bash
python -m sous_axe_1_3_detection.lisibilite_crops --detecteur heuristique
python -m sous_axe_1_3_detection.lisibilite_crops --detecteur yolov8n_graine_11
```

Chaque exécution écrase `resultats/1_3_detection/lisibilite_crops.json` : copier le fichier avant de relancer.
La recette finale se fait sur l'archive d'origine du corpus, pas sur une copie régénérée, dont l'empreinte diffère.
