# Guide d'annotation v1.1 (règle unique 1.1 / 1.3 : confirmation de TCHAKOENG à enregistrer dans JIRA)
Format YOLO normalisé : `classe x_centre y_centre largeur hauteur` avec coordonnées flottantes dans `[0.0, 1.0]` par rapport aux dimensions de l'image.

**Règle de base : au plus UNE boîte par classe et par page (4 boîtes maximum).** Aucune exception : même règle pour tous les annotateurs et pour les labels de référence.

## Fiche des 4 classes officielles (sans synonymes)

| Id | Classe | Inclure | Exclure |
| :--- | :--- | :--- | :--- |
| `0` | `theme` | Toutes les lignes du titre ; la mention « THEME : » / « THÈME : » si elle figure sur la même ligne que le début du titre | Filière, option, période de stage |
| `1` | `auteurs` | Tous les noms d'auteurs, regroupés en une seule boîte | Le mot introductif « Par » ; matricule et option |
| `2` | `encadrants` | Noms et fonctions de TOUS les encadrants (académiques et professionnels) dans UNE SEULE boîte englobante, même si les blocs sont côte à côte ; la boîte commence sous les titres de bloc | Titres de bloc (« Encadreurs Académiques : », « Encadreurs Professionnels : ») |
| `3` | `annee` | La ligne entière « Année Académique : AAAA/AAAA » (ou l'année seule si le libellé est absent) | Dates de stage |

## Règles de cadrage et cas particuliers
- **Une boîte par classe :** si plusieurs blocs de la même classe existent (ex. encadrants à gauche et à droite), tracer une boîte englobant tous les blocs, sans inclure les titres de bloc. Le découpage par personne ou par colonne est fait après la lecture OCR (sous-axe 1.4), pas à l'annotation.
- **Précision des bords :** boîte serrée avec une marge d'environ 8 px sur une page de 1240 × 1754 (proportionnelle sur les autres tailles) ; aucun caractère ni accent ne doit être coupé (un encadré ou fond grisé sert de repère limite).
- **Absence de zone :** si une des 4 informations est absente de la page de garde, ne tracer aucune boîte pour cette classe (ne jamais deviner) et noter l'absence dans `zones_absentes` du registre.
- **Page non-mémoire (`autre`) :** conserver un fichier `.txt` vide.
- **Nom des fichiers :** le `.txt` porte exactement le même nom que l'image.
- **Stabilité géométrique :** ne jamais redresser, rogner ou pivoter une image après son annotation.
- **Confidentialité GitHub :** ne jamais commiter ni pousser de PDF réels, d'images de couvertures nominatives ou d'annotations issues de données réelles dans le dépôt.
- **Contrôle :** deux annotations d'une même page sont en accord si IoU ≥ 0,80 pour chaque classe (`scripts/controle.py`, `scripts/rapport_accord.py`).

## Exemple d'export YOLO (en attente de confirmation) (structure de référence sur `M017_p01.txt`)
```text
0 0.5280 0.5935 0.7880 0.0450
1 0.5295 0.7185 0.6310 0.1090
2 0.4515 0.8680 0.8330 0.1400
3 0.5055 0.9490 0.3230 0.0320
```
*(Lignes : `0` = theme, `1` = auteurs, `2` = encadrants (une boîte englobant académiques et professionnels), `3` = annee).*

## Historique
- v1 (16/12) : une boîte `encadrants` par bloc ; exemple à 5 boîtes.
- v1.1 (17/12) : une boîte par classe (règle unique) ; libellés « THEME : » et « Année Académique : » inclus ; exemple recalculé (union des deux boîtes `encadrants` de v1 : x de 0,0350 à 0,8680, y de 0,7980 à 0,9380).
