# Manifeste et identifiants des documents

## Installation et utilisation
    pip install -r requirements.txt
    python inventaire.py --entree donnees_test --sortie manifest.csv
    python verifier_manifeste.py --entree donnees_test --manifeste manifest.csv

Pour d'autres documents, changer --entree et --sortie.
Attention : relancer l'inventaire remplace le CSV, y compris les colonnes
remplies à la main.

## Règle du document_id
- `DOC-` suivi des 16 premiers caractères du SHA-256 du contenu.
- Le nom et le dossier du fichier ne changent pas l'identifiant.
- Aucun nom de personne dans l'identifiant.

## Doublons
Des copies exactes ont le même document_id. Chaque copie garde sa ligne,
avec l'anomalie `doublon`. Rien n'est supprimé.

## Nommage
- Les scripts ne renomment pas les PDF d'origine.
- Les fichiers dérivés portent le document_id, avec `_p1`, `_p2`...
  s'il y a plusieurs pages.

## Colonnes
document_id, nom_fichier, chemin_relatif (avec `/`), taille_octets, sha256,
etat_lecture, source_kind, document_type, split, anomalie.

- etat_lecture : ok, illisible, protege, inaccessible
- source_kind : real, synthetic ou vide
- document_type : memoire, autre, incertain ou vide
- split : vide tant que l'équipe ne l'a pas décidé (valeur non contrôlée)
- anomalie (séparées par `;`) : doublon, pdf_corrompu, pdf_protege,
  pdf_repare, fichier_vide, acces_impossible

## Limites
- Un PDF modifié, réenregistré ou rescanné reçoit un nouvel identifiant.
- Deux copies exactes ne peuvent pas être distinguées par l'identifiant.
- L'identifiant est une empreinte raccourcie : une collision est très
  improbable et le script de vérification la signale.

## Confidentialité
Ne pas publier les vrais PDF ni le manifeste réel : les noms de fichiers
peuvent contenir des noms de personnes.

## Mise à jour : images et splits
- Le manifeste inventorie les PDF et les images (.jpg, .jpeg, .png).
- Nouvelle anomalie : image_corrompue.
- split : train, validation, test ou vide. Des copies exactes (même
  document_id) doivent avoir le même split : la vérification signale
  sinon une fuite possible.
- Les fichiers vides (fichier_vide) sont gardés au manifeste pour la
  traçabilité mais ne doivent pas être utilisés ni répartis dans les splits.

## Ajouter les colonnes de l'équipe
Ne pas relancer l'inventaire sur un manifeste déjà rempli : il écraserait les
valeurs. Utiliser `fusionner_colonnes.py` avec un CSV `apport.csv` (colonne
document_id et colonnes source_kind, document_type et/ou split), puis relancer
`verifier_manifeste.py`.
