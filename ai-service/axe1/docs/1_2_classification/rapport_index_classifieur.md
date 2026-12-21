# Rapport de travail : HALIMATOU Sadiya (Axe 1)

> Note du 18/12/2026 : les identifiants cités ici (`SYN-MEM-…`, `DOC-…`, `_SCAN`) sont ceux de l'époque. Ils ont été
> remplacés par ceux de la chaîne (`MNM-XXXXXX`) ; la correspondance est dans
> `resultats/1_1_corpus/correspondance_anciens_identifiants.csv` (lot60b : `SYN-MEM-0007` -> `MNM-202007`,
> `SYN-MEM-0007_SCAN` -> `MNM-702007`).


**Tâches des 16 et 17 décembre 2026. État : poussé pour l'intégration**

## 1\. Manifeste des documents (16/12)

**À quoi ça sert :** c’est la liste officielle des fichiers, pour savoir ce que l’on a et reconnaître chaque document.

|Fichier (`ai-service/classification/manifeste/`)|Contenu|
|-|-|
|`manifest.csv`|Les 6 images d’exemple : nom, taille, empreinte, état de lecture, type|
|`correspondance\_ids.csv`|Le lien entre les deux formats d’identifiants (`DOC-…` et `SYN-MEM-…`)|
|`README.md`|L’origine des données et les limites|

L’**empreinte SHA-256** est une signature calculée à partir du contenu : si le fichier change, elle change. L’identifiant `DOC-…` en reprend les 16 premiers caractères.

Le manifeste a été produit avec le script d’inventaire déjà écrit par l’équipe. Vérification : 6 lignes, 0 erreur.

## 2\. Index du classifieur (17/12)

**À quoi ça sert :** le classifieur doit distinguer un « mémoire » d’un « autre » document. L’index réunit, pour chaque document, ce dont il a besoin.

|Fichier|Contenu|
|-|-|
|`ai-service/classification/build\_index.py`|Le script qui construit l’index et refuse les doublons, les fichiers manquants et les labels inconnus|
|`ai-service/classification/index/index\_classifieur.csv`|6 lignes : identifiant, label, split, image, texte, empreinte|
|`tests/test\_build\_index.py`|3 tests automatiques, tous réussis|

## 3\. Limites et points à décider

* Les 6 documents sont tous des « mémoire » : il manque la classe « autre ».
* La colonne `split` (entraînement, validation, test) est vide.
* Le texte vient des données synthétiques d’origine, pas d’une transcription ni d’un OCR.
* L’équipe doit choisir un seul format d’identifiant.

## 4\. Données

Les exemples utilisés sont marqués comme synthétiques. Aucun mémoire réel n’a été ajouté.

