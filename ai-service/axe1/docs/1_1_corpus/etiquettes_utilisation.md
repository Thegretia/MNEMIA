# Étiquettes du corpus (AX1 · Jour 1)

Responsable : TSAGUE TIP Nydhelle

## Contenu
- `sous_axe_1_1_corpus/manifeste/preparer_apport_labels.py` : prépare `apport.csv` (source_kind et document_type) à partir du manifeste
- `docs/1_1_corpus/dictionnaire_classes.md` : définition des classes et provenance synthétique

## Utilisation (dans un terminal, dossier ai-service/axe1/sous_axe_1_1_corpus/manifeste)
1. Préparer `apport.csv`, soit par dossier (`memoire/` et `autre/`), soit avec un fichier `etiquettes.csv` (colonnes `chemin_relatif`, `document_type`) :

       python preparer_apport_labels.py --manifeste manifest.csv --sortie apport.csv --source-kind synthetic --etiquettes etiquettes.csv

   (ou `--regle-dossier` à la place de `--etiquettes`)
2. Fusionner dans le manifeste :

       python fusionner_colonnes.py --manifeste manifest.csv --apport apport.csv --sortie manifest_fusionne.csv
3. Vérifier :

       python verifier_manifeste.py --entree <dossier des documents> --manifeste manifest_fusionne.csv

   Résultat attendu : `Erreurs : 0`

## Règles
- Classes permises : `memoire`, `autre`, `incertain`. Aucun `incertain` ne doit rester avant les splits.
- Un seul `document_type` par `document_id` ; des copies exactes ont la même classe.
- Les fichiers illisibles ou vides ne sont pas étiquetés.
- Le script signale ce qu'il n'a pas pu étiqueter, il ne devine jamais.

## À ne pas publier
`manifest.csv`, `apport.csv`, `etiquettes.csv` réels, le corpus, les PDF et les archives.
