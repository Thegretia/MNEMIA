# Livrables de Nydhelle (Tsague), vendredi 18 au dimanche 20 décembre

Contenu du dossier : `dictionnaire_etiquettes.md`, `referentiel_modele.csv`, `journal_ambiguites.csv`, `controle_referentiel.py`.
Outil nécessaire : Python 3 seul. Le fichier peut s'ouvrir et s'enregistrer depuis Excel (virgule ou point-virgule acceptés).

## Vendredi 18 : référentiel de labels et transcriptions validées
1. Copie `referentiel_modele.csv` en `referentiel.csv` (privé) et supprime les deux lignes d'exemple.
2. Choisis l'échantillon commun aux trois tâches (par exemple les pages de LOT01) : une ligne par `document_id`.
3. Renseigne `source_kind`, `document_type`, les valeurs brutes et normalisées, `zones_presentes`, puis le statut.
4. Contrôle : `python controle_referentiel.py controler --csv referentiel.csv --labels DOSSIER_LABELS_YOLO`.

## Samedi 19 : vérité terrain v1 et ambiguïtés
1. Compare chaque transcription à l'image : les zones listées doivent correspondre aux boîtes (option `--labels`).
2. Chaque cas douteux : statut `ambigu`, texte dans `ambiguite`, ligne dans `journal_ambiguites.csv`.
3. Ajoute `--manifest manifest.csv` pour vérifier source et type contre le manifeste, et `--test test.txt` pour refuser tout document du test scellé.

## Dimanche 20 : référentiel versionné et provenance
1. Corrige jusqu'à 0 erreur.
2. Gèle : `python controle_referentiel.py figer --csv referentiel.csv --version v1 --out DOSSIER_SORTIE`.
3. Tu obtiens `referentiel_v1.csv`, son empreinte SHA-256 et un résumé sans noms. Seul le résumé peut aller sur GitHub.
4. Pour les exemples présentés, utilise uniquement des documents `synthetic`, et précise leur provenance dans le rapport.
