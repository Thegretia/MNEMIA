# Protocole d'annotation des pages de garde (sous-axe 1.3), v0

## Classes (ordre figé)
| Id | Nom | Contenu de la boîte | À exclure |
|----|-----|---------------------|-----------|
| 0 | theme | Toutes les lignes du titre du mémoire | « Thème : », nom du diplôme, filière |
| 1 | auteurs | Noms des étudiants | « Présenté par », matricules |
| 2 | encadrants | Noms des encadrants, avec leurs grades (Pr, Dr, M.) | « Sous la direction de », jury |
| 3 | annee | Année ou année académique (« 2025-2026 ») | « Année académique : » |

## Règles
1. Boîte droite autour de la valeur, marge d'environ 8 px (page de 1240 x 1754), sans couper de lettre ni d'accent.
2. Plusieurs lignes d'une même classe qui se suivent : une seule boîte.
3. Blocs séparés (ex. encadrant académique à gauche, professionnel à droite) : une boîte par bloc.
4. Champ absent ou illisible : aucune boîte, et le noter dans le registre du lot.
5. Page inclinée : boîte droite englobant tout le texte.
6. Ne pas annoter les logos, signatures, tampons, noms d'établissement.

## Fichiers
- Un fichier `<document_id>.txt` par image `<document_id>.png`. Plusieurs pages par document : `<document_id>_p1`, `_p2`.
- Page sans aucune zone (document « autre ») : `.txt` vide, pas de fichier manquant.
- Ligne : `id xc yc w h`, valeurs entre 0 et 1, séparées par des espaces.
- Contrôle : `python verifier_export.py dossier_images dossier_labels`
- Les vraies pages de garde ne vont jamais sur GitHub.
