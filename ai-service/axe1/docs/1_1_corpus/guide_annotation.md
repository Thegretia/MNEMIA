# Guide d'annotation v1 (validé 1.1 / 1.3)
Format YOLO normalisé : `classe x_centre y_centre largeur hauteur` avec coordonnées flottantes dans `[0.0, 1.0]` par rapport aux dimensions de l'image.

## Fiche des 4 classes officielles (sans synonymes)

| Id | Classe | Inclure | Exclure |
| :--- | :--- | :--- | :--- |
| `0` | `theme` | Toutes les lignes du titre ; la mention « THEME : » si elle figure sur la même ligne que le début du titre | Filière, option, période de stage |
| `1` | `auteurs` | Tous les noms d'auteurs, regroupés en une seule boîte s'ils forment un bloc continu | Le mot introductif « Par » |
| `2` | `encadrants` | Noms et fonctions ; une boîte par bloc distinct (ex. encadreurs académiques à gauche, professionnels à droite) | Titres de bloc (« Encadreurs Académiques : », « Encadreurs Professionnels : ») |
| `3` | `annee` | La ligne entière « Année Académique : AAAA/AAAA » | Dates de stage |

## Règles de cadrage et cas particuliers
- **Précision des bords :** boîte serrée avec une légère marge de sécurité ; aucun caractère ni accent ne doit être coupé (un encadré ou fond grisé sert de repère limite).
- **Absence de zone :** si une des 4 informations est absente de la page de garde, ne tracer aucune boîte pour cette classe (ne jamais deviner).
- **Page non-mémoire (`autre`) :** conserver un fichier `.txt` vide.
- **Stabilité géométrique :** ne jamais redresser, rogner ou pivoter une image après son annotation.
- **Confidentialité GitHub :** ne jamais commiter ni pousser de PDF réels, d'images de couvertures nominatives ou d'annotations issues de données réelles dans le dépôt public.

## Exemple d'export YOLO validé (structure de référence sur `M017_p01.txt`)
```text
0 0.5280 0.5935 0.7880 0.0450
1 0.5295 0.7185 0.6310 0.1090
2 0.2055 0.8705 0.3410 0.1350
2 0.6950 0.8635 0.3460 0.1310
3 0.5055 0.9490 0.3230 0.0320
```
*(Lignes : `0` = theme, `1` = auteurs, `2` = encadrants académiques, `2` = encadrants professionnels, `3` = annee).*
