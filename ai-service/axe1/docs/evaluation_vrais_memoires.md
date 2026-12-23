# Première évaluation sur de vrais mémoires

Mesure du 22 décembre 2026, partie développement. Chiffres : `resultats/donnees_reelles/comparaison_versions_developpement.json`. Décision : D23.

## Résultat

Part de champs exacts (thème, auteurs, encadrants, année), 60 mémoires, intervalle bootstrap à 95 % par document.

| Version | Réglage (31) | Contrôle (29) | Thème | Auteurs | Encadrants | Année | CPU, s par page |
|---|---|---|---|---|---|---|---|
| v1.0.0 | 0,452 | 0,388 (0,302 à 0,474) | 0,000 | 0,483 | 0,172 | 0,897 | 2,080 |
| v1.1.0 | 0,669 | 0,621 (0,534 à 0,698) | 0,483 | 0,690 | 0,448 | 0,862 | 2,133 |
| v1.2.0 avant correctif d'orientation | 0,919 | 0,793 (0,689 à 0,888) | 0,724 | 0,793 | 0,759 | 0,897 | 1,570 |
| v1.2.0 sans YOLO | 0,879 | 0,828 (0,750 à 0,897) | 0,759 | 0,862 | 0,793 | 0,897 | 1,546 |
| v1.2.0 | 0,919 | 0,853 (0,784 à 0,914) | 0,793 | 0,862 | 0,793 | 0,966 | 1,824 |

Les quatre colonnes par champ portent sur la moitié de contrôle.

1. v1.0.0, la version de la recette, n'atteint pas la cible de 0,55 sur les vrais mémoires, alors qu'elle obtient 0,951 sur le corpus synthétique. Les couvertures synthétiques ne ressemblent pas assez aux vraies : pas d'encadrants sur deux colonnes, pas de libellé « THEME : », pas de photo.
2. v1.2.0 atteint la cible. Son estimation indépendante est **0,793 (0,689 à 0,888)**. La valeur de 0,853 est mesurée après un correctif d'orientation trouvé en lisant ces mêmes erreurs : elle est optimiste.
3. YOLO ajoute trois champs sur 116 en contrôle (p = 0,25). Le gain n'est pas significatif : d'après la règle 6 de [regles_decision.md](regles_decision.md), un détecteur sous AGPL-3.0 n'est pas justifié par défaut.
4. Aucune régression sur 226 mémoires synthétiques : 0,977 pour v1.2.0, 0,976 pour v1.1.0, 0,968 pour v1.0.0 (`resultats/1_4_extraction/couvertures_reelles_non_regression.json`).
5. Tous les mémoires sont reconnus (60 sur 60). La précision n'est pas mesurée : l'échantillon ne contient aucun autre type de document.

## Méthode

1. Le Drive contient les extraits de 185 des 334 PDF de l'index. 64 sont tirés au sort par leur seul identifiant (32 natifs, 32 scans, graine 20261216). Les 121 autres n'ont pas été ouverts : ils restent utilisables pour le lot scellé réel.
2. Les couvertures sont transcrites avant toute prédiction et l'empreinte de la feuille est relevée. Trois seconds scans d'un même mémoire sont retirés, un document de nature incertaine n'est pas évalué.
3. Les 60 mémoires sont séparés au hasard en deux moitiés, par type de PDF et présence d'une couverture. Les règles de v1.2.0 sont écrites en lisant les erreurs de la moitié « réglage ». Le code est figé dans un commit, puis la moitié « contrôle » est mesurée une fois.
4. Convention de comparaison : celle de D21, et les apostrophes « ’ » et « ' » ainsi que le point final sont confondus. Elle s'applique à toutes les versions.

## Ce que v1.2.0 corrige

| Erreur vue sur les vrais documents | Correction |
|---|---|
| dédicace ou conclusion prise pour une couverture | au moins deux indices de couverture exigés, sinon champs vides envoyés en vérification |
| photo déposée avec une page trois fois plus grande que l'A4, illisible pour l'OCR et lente (14 s par page) | page ramenée à l'A4 |
| encadrants sur deux colonnes mélangés, nom coupé à la ligne | zone coupée à sa gouttière, nom complété par la ligne suivante |
| « Expert système », « Architecte logiciel » gardés comme des noms | une ligne sans titre qui suit un nom titré est une fonction |
| « Sous l'encadrement professionnel de » non reconnu | libellé élargi |
| encadré gris inversé à tort | lecture dans les deux sens, la plus sûre est gardée |
| page droite retournée à 180 degrés par l'OSD (2 couvertures sur 31) | rotation gardée seulement si la page tournée se lit mieux |

Le dernier défaut touche aussi v1.0.0 et v1.1.0, qui ne sont pas modifiées.

## Limites

- Les transcriptions sont faites par un assistant IA et ne sont pas relues par une personne. Une erreur a été trouvée et corrigée (une année notée alors que la couverture n'en porte pas). Les chiffres sont provisoires jusqu'à la relecture.
- L'effectif de contrôle est petit : 29 documents.
- YOLOv8n V1 a été entraîné sur de vraies pages dont la liste est inconnue (R1). La ligne « sans YOLO » n'a pas ce risque.
- Le lot scellé réel n'est pas figé : 149 PDF de l'index manquent dans le Drive.

## Refaire la mesure

```
python -m donnees_reelles.preannotation --source <PDF> --prive <privé> --version v1.2.0
python -m donnees_reelles.comparer_versions --prive <privé> --version v1.1.0=sorties/predictions_v1.1.0.json --version v1.2.0=sorties/predictions_v1.2.0.json --sortie bilan.json
```
