# Module OCR, sous-axe 1.4

Lecture du texte des pages de mémoires (scans, photos, PDF) et mesures d'erreur. Ce module prépare l'extraction des quatre champs (titre, auteurs, encadrants, année) et le texte de page utilisé par la classification et la recherche.

## Prérequis

- Python 3.13
- Tesseract 5 avec les langues `fra`, `eng` et `osd` (module d'orientation)
- Les versions exactes des bibliothèques sont dans `requirements.txt` ; elles correspondent à l'environnement où les tests ont été exécutés.

```
pip install -r requirements.txt
```

## Contenu

| Fichier | Rôle |
|---|---|
| `config/ocr.yaml` | Tous les paramètres : langues, résolution de rendu, modes de segmentation, graine, seuils |
| `src/ocr_archivage/inventaire.py` | Inventaire par page : couche de texte, résolution estimée, rotation du PDF, producteur, SHA-256 du fichier |
| `src/ocr_archivage/pretraitement.py` | Rendu des pages, inversion du texte clair sur fond sombre, orientation par quarts de tour, inclinaison fine |
| `src/ocr_archivage/moteur_ocr.py` | Lecture d'une page ou d'une zone avec Tesseract, confiance par mot, temps de lecture |
| `src/ocr_archivage/metriques.py` | Taux d'erreur de caractères et de mots, intervalle de confiance par rééchantillonnage des documents, test de Wilcoxon apparié |
| `tests/` | Un fichier de tests par module, sur pages synthétiques |

## Utilisation

Depuis ce dossier :

```
PYTHONPATH=src python -m ocr_archivage --configuration config/ocr.yaml inventaire <dossier> <sortie.csv>
PYTHONPATH=src python -m ocr_archivage --configuration config/ocr.yaml lire <fichier> --page 1
```

L'inventaire n'écrit pas les noms de fichiers par défaut, car certains contiennent des noms d'étudiants. Le paramètre `inventaire.inclure_noms_fichiers` le permet.

## Tests

```
python -m pytest
```

Les tests génèrent leurs propres pages synthétiques. Ils vérifient le comportement du code, pas la qualité de l'OCR sur le corpus.

## Limites connues

- La détection d'orientation de Tesseract échoue sur les pages qui contiennent peu de texte. Sur un échantillon de 146 pages de 5 scans, 7 pages ont une confiance d'orientation inférieure à 1 ; parmi les 3 vérifiées à la main, la rotation était fausse ou manquante.
- Le filigrane des applications de scan et la perspective des photos ne sont pas encore traités.
- Les performances de lecture n'ont pas été mesurées contre des transcriptions de référence.

## Données

Aucun document du corpus ni aucun nom n'est versé dans ce dépôt. Les fichiers `.pdf`, `.jpg`, `.png` et `.csv` sont exclus par `.gitignore` dans ce dossier.
