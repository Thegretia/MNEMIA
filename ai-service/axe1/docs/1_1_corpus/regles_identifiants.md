# Règles des identifiants du corpus

Mise à jour du 18/12/2026 : un seul format d'identifiant dans tout l'axe 1, celui du contrat, `MNM-` suivi de six
chiffres. Les formes `DOC-` (empreinte), `R` (empreinte courte), `SYN-MEM-`, `SYN_M_`, `TOY_M_`, `PROV-AUT-`, le suffixe
`_SCAN` et le format du cahier des charges `S99_M_2026_001` ne sont plus produites. Le détail des plages et du lecteur
commun est dans [identifiants_chaine.md](identifiants_chaine.md) ; la table des anciens identifiants est dans
`resultats/1_1_corpus/correspondance_anciens_identifiants.csv`.

## document_id

| Origine | Plage | Attribution |
|---|---|---|
| corpus synthétique principal | `MNM-000001` à `MNM-199999` | numéro d'ordre à la génération (`construire_corpus.py`) |
| lots synthétiques nommés (exemples, lot60, lot60b, lot témoin, générateurs) | `MNM-200001` à `MNM-299999` | lot `LL`, rang `n` : 200000 + 1000 x LL + n (`id_lot`) |
| PDF de démonstration, pages jouets | `MNM-300001` à `MNM-399999` | numéro d'ordre |
| document réel | `MNM-400001` à `MNM-499999` | registre privé : SHA-256 du contenu -> identifiant (`RegistreIdentifiants`) |
| scan simulé d'un document synthétique | `MNM-500001` à `MNM-899999` | identifiant source + 500000 |

- Un document synthétique porte son identifiant dans son nom de fichier (`MNM-702001.pdf`) ; c'est ce nom que lisent
  l'inventaire, le rendu des pages, le pipeline image, la détection et la chaîne de bout en bout.
- Un document réel reçoit son identifiant du registre, d'après son contenu : le nom et le dossier du fichier ne le
  changent pas, deux copies exactes ont le même, un fichier modifié, réenregistré ou rescanné en reçoit un nouveau.
- Le registre (`registre_identifiants.json`) reste dans le dossier privé, jamais dans Git. L'identifiant seul ne
  révèle ni le nom du fichier ni l'empreinte.
- Aucun nom de personne dans l'identifiant.

## Doublons
- Des copies exactes ont le même document_id. Chaque copie garde sa ligne, avec l'anomalie `doublon`. Rien n'est supprimé.
- Les copies exactes doivent avoir le même split : la vérification signale une fuite possible sinon.
- Les fichiers vides ont tous la même empreinte, donc le même identifiant. Ils sont gardés au manifeste pour la traçabilité, mais ils sont inutilisables et exclus des splits.

## Nommage des fichiers dérivés
- Les scripts ne renomment pas les fichiers d'origine d'un corpus réel.
- Les fichiers dérivés (images de pages, labels YOLO, aperçus) portent le document_id : `<doc_id>.png`, `<doc_id>.txt`.
- Plusieurs pages d'un même document : `<doc_id>_p1`, `<doc_id>_p2`...
- Un fichier à l'ancien nom (`SYN-MEM-…`, `DOC-…`) se convertit avec
  `sous_axe_1_1_corpus/annotation/renommer_vers_doc_id.py --lot <lot>`.

## Valeurs autorisées
- etat_lecture : ok, illisible, protege, inaccessible, a_convertir (Word, PowerPoint…), a_extraire (archive zip, rar…), non_pris_en_charge.
- source_kind : real, synthetic ou vide.
- document_type : memoire, autre, incertain ou vide.
- split : train, validation, test ou vide.
- anomalie (séparées par `;`) : doublon, pdf_corrompu, pdf_protege, pdf_repare, fichier_vide, acces_impossible, image_corrompue, format_non_pdf, archive, format_inconnu, identifiant_hors_contrat.

## Inventaire complet
- Tous les fichiers du dossier sont inventoriés, quel que soit leur format, sauf les fichiers cachés et les fichiers système (`.DS_Store`, `Thumbs.db`, `desktop.ini`). Un fichier Word ou une archive n'est donc plus ignoré en silence : il apparaît avec son état et son anomalie, et la vérification signale tout fichier du dossier absent du manifeste.
- Commandes, depuis `ai-service/axe1` :
  `python -m sous_axe_1_1_corpus.manifeste.inventaire --entree <dossier> --sortie <privé>/manifest.csv --source-kind real --registre <privé>/registre_identifiants.json --bilan <privé>/bilan_inventaire.json`
  puis `python -m sous_axe_1_1_corpus.manifeste.verifier_manifeste --entree <dossier> --manifeste <privé>/manifest.csv --registre <privé>/registre_identifiants.json` (code de sortie 1 au moindre écart).
- Deux passages sur le même dossier, avec le même registre, donnent un manifeste identique à l'octet près (ordre trié par chemin).

## Limites
- Deux copies exactes ne peuvent pas être distinguées par l'identifiant ; pour désigner une ligne précise, utiliser chemin_relatif.
- Un identifiant réel n'a de sens qu'avec son registre : perdre le registre, c'est devoir renuméroter le corpus réel.
  Le registre se sauvegarde avec le manifeste privé.

## Confidentialité
Le manifeste d'un corpus réel contient des noms de fichiers qui peuvent contenir des noms de personnes : il ne doit jamais être poussé sur GitHub.
Le registre des identifiants réels (`registre_identifiants.json`) ne doit pas non plus quitter le dossier privé.
