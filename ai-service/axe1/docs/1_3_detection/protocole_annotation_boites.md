# Protocole d'annotation des pages de garde (sous-axe 1.3), v1.1

Aligné sur le guide d'annotation 1.1 (`docs/1_1_corpus/guide_annotation.md`). Auteur : TCHAKOENG DANDE Sosthène (Franky). Intégration et règles de coordonnées outillées : `sous_axe_1_3_detection/format_yolo/regles_boites.py`.

## Classes (ordre figé)
Source unique : `sous_axe_1_3_detection/format_yolo/config/classes.yaml`. Les identifiants ne sont jamais renumérotés. La chaîne YOLO historique (`yolo/data.yaml`, `yolo/common.py`) nomme la classe 0 `titre` : même identifiant, alias de `theme`. Le contrat JSON (`commun/contrats.py`) écrit les mêmes classes en capitales, dans le même ordre. `tests/test_regles_boites.py` contrôle que tous ces fichiers concordent.

| Id | Nom | Contenu de la boîte | À exclure |
|----|-----|---------------------|-----------|
| 0 | theme | Toutes les lignes du titre, avec « Thème : » s'il est sur la même ligne | Nom du diplôme, filière |
| 1 | auteurs | Noms des étudiants | « Présenté par », matricules |
| 2 | encadrants | Noms des encadrants, avec leurs grades (Pr, Dr, M.) | « Sous la direction de », jury |
| 3 | annee | La ligne « Année académique : AAAA-AAAA » (année seule si pas de libellé sur la ligne) | Dates de stage |

## Règles de tracé
Au plus **une boîte par classe et par page** (4 boîtes au plus).

1. Boîte droite autour du contenu défini ci-dessus, marge d'environ 8 px (page de 1240 x 1754, proportionnelle sinon), sans couper de lettre ni d'accent.
2. Plusieurs lignes d'une même classe qui se suivent : une seule boîte.
3. Blocs séparés (ex. encadrants à gauche et à droite) : une seule boîte englobante, sous les titres de bloc.
4. Champ absent ou illisible : aucune boîte, et le noter dans le registre du lot.
5. Page inclinée : boîte droite englobant tout le texte.
6. Ne pas annoter les logos, signatures, tampons, noms d'établissement.

## Règles de coordonnées (format YOLO)
- Une ligne par boîte : `id xc yc w h`, séparés par des espaces.
- `xc`, `yc` : centre de la boîte ; `w`, `h` : largeur et hauteur. Tout est divisé par la largeur ou la hauteur de l'image, donc entre 0 et 1, avec six décimales.
- Conversion depuis des coins en pixels `(x0, y0, x1, y1)` : `xc = (x0 + x1) / 2 / L`, `yc = (y0 + y1) / 2 / H`, `w = (x1 - x0) / L`, `h = (y1 - y0) / H`, après bornage à l'image (`regles_boites.vers_yolo`). Le retour se fait avec `regles_boites.depuis_yolo`.
- `w` et `h` strictement positifs ; la boîte reste dans l'image (tolérance d'arrondi 1e-4).
- Taille minimale : 8 px de large et 4 px de haut à 1240 x 1754. En dessous, c'est un clic parasite.
- Origine en haut à gauche, axe y vers le bas (convention YOLO et des images).

## Fichiers
- Un fichier `<document_id>.txt` par image `<document_id>.png`. Plusieurs pages par document : `<document_id>_p1`, `_p2`.
- Page sans aucune zone (document « autre ») : `.txt` vide, pas de fichier manquant.
- Contrôle : `python -m sous_axe_1_3_detection.format_yolo.verifier_export dossier_images dossier_labels` (depuis `ai-service/axe1`).
- Les vraies pages de garde ne vont jamais sur GitHub.

## Historique
- v0 (16/12) : une boîte par bloc pour les encadrants.
- v1.1 (17/12) : une boîte par classe et par page, libellés « Thème : » et « Année académique : » inclus sur la ligne ; contrôle de la règle ajouté à `verifier_export.py`.
- v1.1 outillée (18/12) : règles de coordonnées dans `regles_boites.py`, lot témoin et vérificateur alignés sur la règle unique.
