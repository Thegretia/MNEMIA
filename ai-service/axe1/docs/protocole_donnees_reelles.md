# Protocole des vrais mémoires

Rédigé le 16 décembre 2026, avant tout traitement des vrais mémoires. Les règles de décision ci-dessous ne changeront pas après les premiers résultats.

## 1 Objet

Vérifier que la version figée v0.5.0, conçue et réglée sur le corpus synthétique, tient sur les vrais mémoires du département. Ce travail est un résultat complémentaire : la recette officielle de l'axe 1 reste le test scellé synthétique du 20 décembre 2026.

Mise à jour du 21 décembre 2026 : la version évaluée est v1.0.0 (D18), comparée à v1.1.0, candidate pour les vraies couvertures (D19 et D20). La comparaison se fait sur la partie développement, avec la convention de D21. Les documents qui ont servi à entraîner ou à valider YOLOv8n V1 sont exclus du lot scellé réel.

Mise à jour du 22 décembre 2026 (D23) : première mesure sur 60 mémoires de développement, transcrits par un assistant IA avant toute prédiction. v1.2.0 devient la candidate.

## 2 Confidentialité

1. Les vrais mémoires portent des noms d'étudiants et d'encadrants. Ni PDF, ni nom de fichier, ni texte extrait n'entre dans le dépôt.
2. Tout ce qui est nominatif reste dans le dossier privé du Drive : manifeste, prédictions, feuille d'annotation, file de vérification.
3. Seuls les fichiers du sous-dossier `publiable` peuvent être commités : effectifs, temps, taux et intervalles.
4. Les identifiants des vrais mémoires sont ceux de la chaîne, `MNM-400001` à `MNM-499999`, attribués par le registre privé `<dossier privé>/registre_identifiants.json` d'après le SHA-256 du contenu : ils ne révèlent ni le nom du fichier ni l'empreinte, et le registre ne quitte pas le dossier privé (mise à jour du 18/12, avant : `R` suivi de 12 caractères hexadécimaux).
5. Le traitement a lieu sur Colab, donc sur des serveurs de Google. L'enseignante a autorisé le travail sur ces données ; une confirmation écrite (un courriel suffit) doit couvrir le traitement sur Colab, l'indexation du texte intégral et la durée de conservation. Je ne suis pas juriste.

## 3 Inventaire et partage

1. Les copies exactes (même SHA-256) sont fusionnées.
2. Les quasi-copies sont regroupées par le texte de couverture, avec le seuil 0,0482 retenu en D1. Depuis D14 (19 décembre 2026), la signature est prise sur la première des trois premières pages qui compte au moins 100 caractères, pour ne pas confondre deux pages de dédicace. Ce seuil a été mesuré sur le synthétique ; le nombre de groupes formés sur les vrais mémoires sera relu à la main sur un échantillon avant l'annotation. Depuis D15, les fichiers d'un même mémoire (couverture seule et corps, natif et scan) sont reliés dans le fichier privé `liens_memoire.csv` et le partage se fait par mémoire.
3. Les groupes entiers sont tirés, stratifiés par type de PDF, vers le développement (60 %) ou le lot scellé réel (40 %), graine 20261216.
4. L'empreinte du lot scellé réel est commitée avant toute annotation de ce lot. Elle se recalcule depuis le manifeste ; l'évaluation refuse de s'ouvrir si elle diffère.

## 4 Annotation

La feuille `annotation_a_remplir.csv` ne contient aucune prédiction. L'annotateur ne consulte pas le dossier `sorties` avant d'avoir fini.

| Colonne | Contenu |
|---|---|
| est_memoire | oui ou non |
| theme | titre tel qu'imprimé sur la couverture, casse et accents conservés |
| auteurs | noms dans l'ordre de la couverture, séparés par un point-virgule |
| encadrants | même règle que les auteurs |
| annee | telle qu'imprimée, par exemple 2024 ou 2023-2024 |
| commentaire | cas douteux, couverture absente, page illisible |

Un champ absent de la couverture reste vide. Vingt documents de la partie développement sont annotés par deux personnes, pour mesurer l'accord entre annotateurs avant d'interpréter les écarts.

## 5 Mesures et règles de décision

Champs évalués : theme, auteurs, encadrants, annee. Le résumé est exclu, son annotation sur des mémoires de plus de cent pages dépassant le budget.

1. O1 : rappel des mémoires, intervalle bootstrap à 95 % par document. Atteint si la valeur est au moins 0,85 ; si la borne basse passe sous 0,85, le résultat est déclaré fragile.
2. O3 : part de champs exactement corrects, de bout en bout (un mémoire manqué compte ses quatre champs comme faux), intervalle bootstrap par document. Atteint si la valeur est au moins 0,55, avec la même réserve.
3. O5 : temps CPU par document et par page lue, avec le modèle de processeur relevé. Colab n'est pas la machine de référence ; ce temps complète la mesure officielle et ne la remplace pas.
4. La partie développement sert à l'analyse des erreurs et peut être évaluée plusieurs fois. Toute correction issue de cette analyse passe par la boucle contrôlée : nouvelle version, comparaison sur la référence figée et le jeu de régression, promotion humaine.
5. Le lot scellé réel est évalué une seule fois, sur la version finale, avec le nom de la personne qui l'autorise.

## 6 Calendrier

Le travail est borné à une journée, le 17 décembre 2026 : inventaire, passage de la chaîne, annotation de la partie développement. Il ne doit retarder ni la mesure O5 ni le test scellé synthétique du 20 décembre. L'évaluation du lot scellé réel relève de la feuille de route si l'annotation n'est pas finie à temps.

## 7 Reproduction

Notebook `notebooks/colab_donnees_reelles.ipynb`, ou en ligne de commande :

```
python -m donnees_reelles.inventaire --source <PDF> --prive <privé> --publier
python -m donnees_reelles.preannotation --source <PDF> --prive <privé> --version v1.0.0 --publier
python -m donnees_reelles.preannotation --source <PDF> --prive <privé> --version v1.1.0 --publier
python -m donnees_reelles.evaluation --prive <privé> --partie developpement --version v1.0.0 --publier
python -m donnees_reelles.evaluation --prive <privé> --partie developpement --version v1.1.0 --publier
```
