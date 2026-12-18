# Lot témoin d'annotations YOLO

Cinq pages de garde **fictives** et leurs annotations. Aucune donnée réelle.

## Contenu
- images/ : les pages
- labels/ : un fichier .txt par image, de même nom
- apercus/ : les images avec leurs rectangles
- classes.yaml : numéros et noms des classes
- verifier_lot_temoin.py (dans `sous_axe_1_3_detection/format_yolo/`) : vérification automatique
- correspondance_noms.csv : anciens noms et doc_id

## Classes (ordre figé)
0 theme, 1 auteurs, 2 encadrants, 3 annee

## Format d'une ligne
classe x_centre y_centre largeur hauteur
Valeurs séparées par des espaces, coordonnées entre 0 et 1.

## Règles d'annotation (validées par l'équipe)
- Le rectangle entoure la valeur seulement, pas son titre.
- Marge d'environ 8 px sur une page de 1240 x 1754, proportionnelle aux autres
  tailles, sans couper de lettre ni d'accent, sans toucher le titre ni la zone voisine.
- Thème sur plusieurs lignes : un seul rectangle.
- Noms dans un même bloc : un seul rectangle.
- Noms dans des blocs séparés : un seul rectangle qui englobe tous les blocs, sans les
  titres de bloc (guide d'annotation 1.1, règle d'une boîte par classe et par page).
- Zone absente : aucune ligne.
- Document « autre » : fichier .txt vide.
- Noms de fichiers : doc_id du manifeste, identique pour l'image et le .txt
  (_p1, etc. si plusieurs pages). Les fichiers du lot portent leur doc_id de la chaîne, lot 3 : MNM-203001 à MNM-203005 (depuis le 18/12) ; l'ancienne numérotation page_00X et l'ancien identifiant DOC-… sont dans correspondance_noms.csv.

## Lancer la vérification
Testé avec Python 3.13.18. Depuis `ai-service/axe1` :

    pip install -r requirements.txt
    python sous_axe_1_3_detection/format_yolo/verifier_lot_temoin.py

Résultat attendu :
5 images, 19 annotations, 0 erreur(s), 0 avertissement(s)

Un .txt vide donne un avertissement : vérifier que la page est bien « autre ».
