# Protocole d'annotation des pages de garde (sous-axe 1.3), v1.1 (aligné sur le guide 1.1)

## Classes (ordre figé)
| Id | Nom | Contenu de la boîte | À exclure |
|----|-----|---------------------|-----------|
| 0 | theme | Toutes les lignes du titre, avec « Thème : » s'il est sur la même ligne | Nom du diplôme, filière |
| 1 | auteurs | Noms des étudiants | « Présenté par », matricules |
| 2 | encadrants | Noms des encadrants, avec leurs grades (Pr, Dr, M.) | « Sous la direction de », jury |
| 3 | annee | La ligne « Année académique : AAAA-AAAA » (année seule si pas de libellé sur la ligne) | Dates de stage |

## Règles
Au plus **une boîte par classe et par page**.

1. Boîte droite autour du contenu défini ci-dessus, marge d'environ 8 px (page de 1240 x 1754), sans couper de lettre ni d'accent.
2. Plusieurs lignes d'une même classe qui se suivent : une seule boîte.
3. Blocs séparés (ex. encadrants à gauche et à droite) : une seule boîte englobante, sous les titres de bloc.
4. Champ absent ou illisible : aucune boîte, et le noter dans le registre du lot.
5. Page inclinée : boîte droite englobant tout le texte.
6. Ne pas annoter les logos, signatures, tampons, noms d'établissement.

## Fichiers
- Un fichier `SYN-MEM-NNNN.txt` par image `SYN-MEM-NNNN.png`. Plusieurs pages par document : `SYN-MEM-NNNN_p001`, `_p002`.
- Page sans aucune zone (document « autre ») : `.txt` vide, pas de fichier manquant.
- Ligne : `id xc yc w h`, valeurs entre 0 et 1, séparées par des espaces.
- Contrôle : `python verifier_export.py dossier_images dossier_labels`
- Les vraies pages de garde ne vont jamais sur GitHub.
