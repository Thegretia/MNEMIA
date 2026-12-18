# Rapport — Jour 2  : pipeline image pour MobileNetV3

**MNEMIA · Axe 1 · Sous-axe 1.2 Classification** · Auteure : MENEHENOUE Cyrielle Gladys
**Tâche du plan collectif :** préparer les images de couvertures (rendu, redimensionnement, normalisation).
**Livrable attendu :** pipeline image prêt pour MobileNetV3.

## 1. Résultat
- Module `sous_axe_1_2_classification/pipeline_image.py` : un fichier (PDF, PNG, JPEG, TIFF) devient un tableau `float32` de forme **(3, 224, 224)**, normalisé ImageNet, prêt pour MobileNetV3.
- Testé sur **60 scans synthétiques (lot60b de Djontu)** : **60/60 sans alerte**, forme `3x224x224`, valeurs entre -2,118 et 2,640, **47 ms par page en moyenne** (62 ms au maximum) sur CPU, rendu du PDF compris.
- Testé aussi sur les **60 couvertures propres de Nerge** (PNG) : 60/60 sans alerte, 28 ms par page.
- **12 tests pytest réussis** ; `ruff check` et `ruff format` sans erreur.

## 2. Ce que fait le pipeline
| Étape | Règle |
|---|---|
| Chargement | PDF : page 1 rendue à 150 dpi (PyMuPDF) ; image : ouverte telle quelle |
| Couleur | Conversion en RVB ; une transparence est posée sur fond blanc |
| Taille | Carré 224 × 224 : `letterbox` (ratio conservé, marges blanches, **choix par défaut**) ou `stretch` (étirement) |
| Normalisation | `(pixel / 255 − moyenne) / écart-type` par canal, avec moyenne = (0,485 ; 0,456 ; 0,406) et écart-type = (0,229 ; 0,224 ; 0,225) |
| Contrôle | Forme, type, valeurs finies, page non uniforme (écart-type par canal) |
| Lot | Un fichier illisible est isolé (`ERREUR`) sans arrêter le lot ; rattachement au `document_id` du manifeste (format d'Aelle) |

## 3. Décisions et justifications
1. **224 × 224** : taille d'entrée standard de MobileNetV3, proposée comme point de départ dans le dossier de conception.
2. **Statistiques ImageNet** : les poids pré-entraînés (transfert d'apprentissage) ont été appris avec cette normalisation.
3. **Pas de recadrage central** : le prétraitement torchvision classique redimensionne à 256 puis recadre à 224, ce qui couperait les bords d'une page de garde (titre, année). On garde la page entière.
4. **`letterbox` par défaut** : aucune déformation de la mise en page (la zone utile fait 158 × 224 px). `stretch` utilise tous les pixels (224 × 224) mais déforme la page. **Le choix définitif doit être tranché par la comparaison sur validation** Les deux modes sont disponibles et leurs index sont fournis.
5. **150 dpi** : donne une page de 1240 × 1754 px, identique à celle du lot de Djontu.

## 4. Limites
- À 224 px de côté, le texte n'est plus lisible : la classification s'appuie sur la **mise en page** (logos, cadres, blocs), pas sur le texte (c'est le rôle de la branche GRU).
- Contrôlé avec numpy/Pillow, **pas avec le vrai modèle** : torch n'est pas installé dans l'environnement de test. La forme et la normalisation suivent la convention torchvision ; l'essai réel avec MobileNetV3 revient à Nerge.
- Données **synthétiques uniquement**, peu dégradées. À revalider sur des scans plus abîmés.
- Seule la première page est utilisée ; la recherche de la vraie page de garde sur les PDF réels (OCR) n'est pas traitée ici.


## 6. Compte rendu Jira
- **Travail réalisé :** pipeline de rendu, redimensionnement et normalisation des couvertures pour MobileNetV3.
- **Livrable :** `pipeline_image.py`, tests, index CSV, rapport.
- **Tests exécutés et résultats :** 12 tests pytest réussis ; `ruff check` et `ruff format` sans erreur ; 60/60 scans et 60/60 couvertures traités sans alerte.
- **Métriques :** 47 ms par page en moyenne (CPU, rendu inclus) ; sortie (3, 224, 224) `float32`, valeurs de −2,118 à 2,640.
- **Blocage** choix `letterbox` ou `stretch` à confirmer sur validation ; vérification avec torch réel à faire.
