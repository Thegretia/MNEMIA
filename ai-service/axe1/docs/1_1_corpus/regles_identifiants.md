# Règles des identifiants du corpus

## document_id
- Valeur : `DOC-` suivi des 16 premiers caractères du SHA-256 du contenu du fichier.
- Le nom et le dossier du fichier ne changent pas l'identifiant : un fichier renommé ou déplacé garde son identifiant.
- Aucun nom de personne dans l'identifiant.
- Un fichier modifié, réenregistré ou rescanné reçoit un nouvel identifiant.

## Doublons
- Des copies exactes ont le même document_id. Chaque copie garde sa ligne, avec l'anomalie `doublon`. Rien n'est supprimé.
- Les copies exactes doivent avoir le même split : la vérification signale une fuite possible sinon.
- Les fichiers vides ont tous la même empreinte, donc le même identifiant. Ils sont gardés au manifeste pour la traçabilité, mais ils sont inutilisables et exclus des splits.

## Nommage des fichiers dérivés
- Les scripts ne renomment pas les fichiers d'origine.
- Les fichiers dérivés (images de pages, labels YOLO, aperçus) portent le document_id : `<document_id>.png`, `<document_id>.txt`.
- Plusieurs pages d'un même document : `<document_id>_p1`, `<document_id>_p2`...

## Valeurs autorisées
- etat_lecture : ok, illisible, protege, inaccessible.
- source_kind : real, synthetic ou vide.
- document_type : memoire, autre, incertain ou vide.
- split : train, validation, test ou vide.
- anomalie (séparées par `;`) : doublon, pdf_corrompu, pdf_protege, pdf_repare, fichier_vide, acces_impossible, image_corrompue.

## Limites
- Deux copies exactes ne peuvent pas être distinguées par l'identifiant ; pour désigner une ligne précise, utiliser chemin_relatif.
- L'identifiant est une empreinte raccourcie : une collision est très improbable et la vérification du manifeste la signale.

## Confidentialité
Le manifeste d'un corpus réel contient des noms de fichiers qui peuvent contenir des noms de personnes : il ne doit jamais être poussé sur GitHub.