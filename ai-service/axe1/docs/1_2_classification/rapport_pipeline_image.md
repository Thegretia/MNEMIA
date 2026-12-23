# Rapport : Jour 2  : pipeline image pour MobileNetV3

## Mise à jour du 18/12 : identifiants de la chaîne

| | Valeur |
|---|---|
| Entrée | `--corpus` : page 1 des documents du développement ; `--src` : dossier de fichiers nommés `MNM-XXXXXX` (`MNM-000012.pdf`, `MNM-000012_p1.png`) |
| Sortie | `index_images_224.csv` ou `index_images_320x224.csv` : `doc_id, fichier, split, largeur_source, hauteur_source, forme, moyenne, ecart_type, min, max, duree_ms, alertes` ; aperçus PNG avec `--apercus` |
| Formes | 224 x 224 (défaut) ou portrait 320 x 224 (`--portrait`), le réglage retenu par NOUMEDEM |
| Commande | `python -m sous_axe_1_2_classification.pipeline_image --corpus --portrait --out <dossier privé>` |

L'identifiant `DOC-` + SHA-256 n'est plus calculé : il est lu dans le nom du fichier. Un nom sans identifiant
est signalé (`doc_id_hors_contrat`) ; le manifeste facultatif est `documents.json` ou un CSV à colonne `doc_id`.

Résultat du 18/12 sur le corpus synthétique : 490 pages en 320 x 224, 0 alerte, 7 s sur CPU
(`resultats/1_2_classification/index_images_320x224.csv`). Les index du lot60b ci-dessous
(`index_images_224_lot60b_*.csv`) ont été convertis : colonne `doc_id` (`MNM-7020NN`) au lieu de `document_id` (`DOC-…`).


**MNEMIA · Axe 1 · Sous-axe 1.2 Classification** · Auteure : MENEHENOUE Cyrielle Gladys
**Tâche du plan collectif :** préparer les images de couvertures (rendu, redimensionnement, normalisation).
**Livrable attendu :** pipeline image prêt pour MobileNetV3.

## 1. Résultat
- Module `sous_axe_1_2_classification/pipeline_image.py` : un fichier (PDF, PNG, JPEG, TIFF) devient un tableau `float32` de forme **(3, 224, 224)**, normalisé ImageNet, prêt pour MobileNetV3.
- Testé sur **60 scans synthétiques (lot60b de Djontu)** : **60/60 sans alerte**, forme `3x224x224`, valeurs entre -2,118 et 2,640, **47 ms par page en moyenne** (62 ms au maximum) sur CPU, rendu du PDF compris.
- Testé aussi sur les **60 couvertures propres de Nerge** (PNG) : 60/60 sans alerte, 28 ms par page.
- **13 tests pytest réussis** (dont la concordance avec la branche entraînée, ajoutée le 18/12) ; `ruff check` et `ruff format` sans erreur.

## 2. Ce que fait le pipeline
| Étape | Règle |
|---|---|
| Chargement | PDF : page 1 rendue à 150 dpi (PyMuPDF) ; image : ouverte telle quelle |
| Couleur | Conversion en RVB ; une transparence est posée sur fond blanc |
| Taille | Carré 224 × 224 : `stretch` (étirement bilinéaire, **par défaut depuis le 18/12**) ou `letterbox` (ratio conservé, marges blanches) |
| Normalisation | `(pixel / 255 − moyenne) / écart-type` par canal, avec moyenne = (0,485 ; 0,456 ; 0,406) et écart-type = (0,229 ; 0,224 ; 0,225) |
| Contrôle | Forme, type, valeurs finies, page non uniforme (écart-type par canal) |
| Lot | Un fichier illisible est isolé (`ERREUR`) sans arrêter le lot ; rattachement au `document_id` du manifeste (format d'Aelle) |

## 3. Décisions et justifications
1. **224 × 224** : taille d'entrée standard de MobileNetV3, proposée comme point de départ dans le dossier de conception.
2. **Statistiques ImageNet** : les poids pré-entraînés (transfert d'apprentissage) ont été appris avec cette normalisation.
3. **Pas de recadrage central** : le prétraitement torchvision classique redimensionne à 256 puis recadre à 224, ce qui couperait les bords d'une page de garde (titre, année). On garde la page entière.
4. **`stretch` par défaut (révision du 18/12 à l'intégration)** : le modèle de `branche_image_mobilenetv3.py` (NOUMEDEM) est entraîné avec `transforms.Resize((224, 224))`, un étirement bilinéaire. Donner à l'inférence des pages `letterbox` lui montrerait des images qu'il n'a jamais vues. `stretch` est donc le défaut, en bilinéaire, et `tests/test_pipeline_image.py` vérifie qu'il redonne la transformation d'évaluation de la branche à 1e-4 près. `letterbox` (aucune déformation, zone utile de 158 × 224 px) reste disponible : l'adopter demande de réentraîner la branche avec le même prétraitement et de comparer sur validation.
5. **150 dpi** : donne une page de 1240 × 1754 px, identique à celle du lot de Djontu.

## 4. Limites
- À 224 px de côté, le texte n'est plus lisible : la classification s'appuie sur la **mise en page** (logos, cadres, blocs), pas sur le texte (c'est le rôle de la branche GRU).
- Contrôlé avec numpy/Pillow et, depuis le 18/12, contre la transformation torchvision de la branche entraînée. L'essai de bout en bout avec le modèle MobileNetV3 revient à Nerge.
- Données **synthétiques uniquement**, peu dégradées. À revalider sur des scans plus abîmés.
- Seule la première page est utilisée ; la recherche de la vraie page de garde sur les PDF réels (OCR) n'est pas traitée ici.


## 5. Compte rendu Jira
- **Travail réalisé :** pipeline de rendu, redimensionnement et normalisation des couvertures pour MobileNetV3.
- **Livrable :** `pipeline_image.py`, tests, index CSV, rapport.
- **Tests exécutés et résultats :** 13 tests pytest réussis ; `ruff check` et `ruff format` sans erreur ; 60/60 scans et 60/60 couvertures traités sans alerte.
- **Métriques :** 47 ms par page en moyenne (CPU, rendu inclus) ; sortie (3, 224, 224) `float32`, valeurs de −2,118 à 2,640.
- **Décision :** `stretch` par défaut, aligné sur l'entraînement ; `letterbox` seulement avec un réentraînement comparé.
