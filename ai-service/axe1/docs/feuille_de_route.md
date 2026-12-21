# Livrable v1.0 et feuille de route de l'axe 1

## 1 Contenu de la version livrée le 20 décembre 2026

La version figée v0.5.0 comprend :

1. le générateur du corpus synthétique, la détection des doublons, le découpage groupé et le test scellé avec son empreinte publiée ;
2. quatre classifieurs mesurés dans le même protocole (TF-IDF et régression logistique, pixels réduits et régression logistique, GRU, MobileNetV3-Small) et la fusion des scores ;
3. trois détecteurs de zones mesurés dans le même protocole (zones fixes, heuristique de mise en page, YOLOv8n) ;
4. l'OCR (Tesseract, EasyOCR comparé), le prétraitement retenu et l'extraction vers `extraction.json` et `catalogue.csv` ;
5. le pipeline intégré, la boucle d'apprentissage contrôlée (registre, porte de promotion, file de vérification, corrections versionnées) et l'évaluation scellée outillée.

La v1.0 du projet correspond à cette version une fois l'évaluation scellée du 20 décembre exécutée et publiée. Les points ci-dessous en sont exclus et relèvent de la feuille de route.

## 2 Travaux reportés

Les estimations sont des ordres de grandeur en jours-personne pour un membre de l'équipe ; elles ne sont pas mesurées.

| Travail | Raison du report | Estimation |
|---|---|---|
| Corpus réel annoté du département, avec manifeste de hachages sur stockage à accès contrôlé | accord écrit nécessaire sur l'indexation du texte intégral et la conservation ; aucune donnée réelle autorisée pendant le sprint | 5 à 10 jours, hors délai administratif |
| Seconde évaluation sur données réelles, avec un second lot scellé et sa propre empreinte | dépend du corpus réel ; les résultats synthétiques ne garantissent aucun transfert | 2 jours |
| MobileNetV3-Small initialisé sur ImageNet | l'hôte des poids préentraînés de torchvision est refusé par le réseau de l'environnement de calcul ; sans préentraînement le modèle reste proche du hasard (AUC 0,58) | 1 jour une fois l'hôte autorisé |
| Augmentations d'image et réglage des hyperparamètres en validation croisée imbriquée | budget CPU du sprint ; aucun hyperparamètre n'a été réglé, ce qui évite toute fuite mais laisse une marge de progrès inconnue | 2 à 3 jours |
| YOLOv8n à 640 pixels et plus de 30 époques, sur GPU | budget CPU ; 30 époques à 512 pixels imposées par le calcul disponible | 1 jour avec GPU |
| Détecteur appris sous licence permissive (par exemple un Faster R-CNN de torchvision, BSD-3-Clause) | réduire la dépendance à l'AGPL-3.0 si un modèle appris devient nécessaire sur données réelles | 2 jours |
| Grille plus fine de marge de recadrage et règles d'extraction réglées sur données réelles | l'heuristique et les règles sont conçues sur les gabarits du générateur | 2 jours |
| Vérification des références méthodologiques non lues | hôtes des éditeurs refusés par le réseau | 0,5 jour |

## 3 Risques de calendrier

1. L'entraînement de YOLOv8n sur CPU (3 graines) consomme l'essentiel du budget de calcul restant ; le protocole réduit effectivement exécuté est consigné dans le journal de décisions.
2. Le push vers le dépôt GitHub dépend de l'accès de l'application GitHub au dépôt de l'organisation ; tant qu'il échoue, le livrable n'existe que dans l'archive zip et dans la branche locale.
3. L'évaluation scellée exige la présence du responsable technique le 20 décembre ; la livraison ferme le même jour à 23 h 59 sans prolongation.
