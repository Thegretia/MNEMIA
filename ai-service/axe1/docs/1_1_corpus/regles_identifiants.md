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
- etat_lecture : ok, illisible, protege, inaccessible, a_convertir (Word, PowerPoint…), a_extraire (archive zip, rar…), non_pris_en_charge.
- source_kind : real, synthetic ou vide.
- document_type : memoire, autre, incertain ou vide.
- split : train, validation, test ou vide.
- anomalie (séparées par `;`) : doublon, pdf_corrompu, pdf_protege, pdf_repare, fichier_vide, acces_impossible, image_corrompue, format_non_pdf, archive, format_inconnu.

## Inventaire complet
- Tous les fichiers du dossier sont inventoriés, quel que soit leur format, sauf les fichiers cachés et les fichiers système (`.DS_Store`, `Thumbs.db`, `desktop.ini`). Un fichier Word ou une archive n'est donc plus ignoré en silence : il apparaît avec son état et son anomalie, et la vérification signale tout fichier du dossier absent du manifeste.
- Commandes, depuis `ai-service/axe1` :
  `python -m sous_axe_1_1_corpus.manifeste.inventaire --entree <dossier> --sortie <privé>/manifest.csv --source-kind real --bilan <privé>/bilan_inventaire.json`
  puis `python -m sous_axe_1_1_corpus.manifeste.verifier_manifeste --entree <dossier> --manifeste <privé>/manifest.csv` (code de sortie 1 au moindre écart).
- Deux passages sur le même dossier donnent un manifeste identique à l'octet près (ordre trié par chemin).

## Conventions d'identifiants dans l'axe 1
Quatre formes coexistent ; aucune ne contient de nom de personne.

| Forme | Où | Construction | Lien avec les autres |
|---|---|---|---|
| `DOC-` + 16 hex | manifeste du corpus (inventaire, typologie, découpage réel, annotation YOLO) | SHA-256 du contenu, 16 premiers caractères | `R` + 12 premiers caractères du même SHA-256 donne l'identifiant de `donnees_reelles` |
| `R` + 12 hex | `donnees_reelles/` (protocole des vrais mémoires) | SHA-256 du contenu, 12 premiers caractères | se déduit du `DOC-` |
| `MNM-` + 6 chiffres | corpus synthétique et contrats JSON (`commun/contrats.py`) | numéro d'ordre attribué à la génération | table `doc_id` → `sha256` dans `documents.json` |
| `SYN-MEM-` + 4 chiffres | exemples de couvertures synthétiques | numéro d'ordre | exemples seulement, hors chaîne |

Règle pour tout nouveau code : un document réel est désigné par `DOC-` ; un document du corpus synthétique par `MNM-`. Les contrats JSON n'acceptent que `MNM-` : ils décrivent le corpus synthétique.

## Limites
- Deux copies exactes ne peuvent pas être distinguées par l'identifiant ; pour désigner une ligne précise, utiliser chemin_relatif.
- L'identifiant est une empreinte raccourcie : une collision est très improbable et la vérification du manifeste la signale.

## Confidentialité
Le manifeste d'un corpus réel contient des noms de fichiers qui peuvent contenir des noms de personnes : il ne doit jamais être poussé sur GitHub.