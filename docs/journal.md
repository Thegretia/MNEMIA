# Journal du projet

Décisions, points de contrôle, changements, résultats mesurés et problèmes rencontrés. Pour l'axe 1, chaque décision est détaillée (contexte, options, critère, résultat chiffré, choix, alternative écartée) dans `ai-service/axe1/docs/journal_decisions.md`, et les règles écrites avant les mesures dans `ai-service/axe1/docs/regles_decision.md`. Les chiffres ci-dessous viennent des fichiers de `ai-service/axe1/resultats/` ; ils sont mesurés sur la validation du corpus synthétique, pas sur le test scellé.

## Axe 1 : synthèse des décisions

| Réf. | Décision | Résultat mesuré | Choix |
|---|---|---|---|
| D1 | Seuil de doublons | 12 paires injectées retrouvées, 560 groupes | seuil 0,0482 |
| D2 | Découpage et scellement | 82 documents au test, 490 au développement, aucun groupe partagé | 5 plis groupés et stratifiés |
| D3 | Prétraitement OCR des scans | test de permutation unilatéral sur 50 documents de confirmation, p = 0,0058 | normalisation du fond |
| D5 | Branches de classification | AUC sur 15 mesures : TF-IDF 1,000 ; GRU 1,000 ; pixels 0,856 ; MobileNetV3 sans préentraînement 0,583 | TF-IDF et pixels ; GRU et MobileNetV3 livrés et mesurés |
| D6 | Fusion et seuil | AUC 1,0 pour toutes les options, p = 1,0 | branche seule, seuil 0,5095 |
| D7 | Marge de recadrage | 0,979 de champs exacts contre 0,925 sans marge, McNemar p = 1,4 x 10^-10 | 0,005 |
| D9 | Moteur OCR | CER 0,0087 (Tesseract) contre 0,0601 (EasyOCR), n = 92 | Tesseract |
| D10 | Détecteur | mAP@0,5 : heuristique 0,974 ; YOLOv8n 0,998 à 1,0, écart non significatif | heuristique (licence permissive) |
| D11 | Bout en bout | 0,951 de champs exacts (IC 0,916 à 0,982, 45 mémoires) ; 0,30 s par page | gel de v0.5.0 |
| D12 | Pages lues | exactitude inchangée, 0,951 | deux pages pour classer, dix pour le résumé |
| D13 | Rescellement du test | archive d'origine perdue, régénération non reproductible octet pour octet | en attente de validation du responsable d'axe |

## Axe 1 : points de contrôle

| Date | Point | État |
|---|---|---|
| 16 décembre 2026 | Sous-axe 1.1, corpus et test scellé | empreinte publiée |
| 17 décembre 2026 | Sous-axe 1.2, classification | v0.5.0 figée |
| 18 décembre 2026 | Sous-axe 1.3, détection | heuristique retenue, YOLOv8n mesuré |
| 19 décembre 2026 | Sous-axe 1.4 et intégration | commande unique exécutable depuis un clone neuf |
| 20 décembre 2026 | Recette sur le test scellé | à faire après le gel de v1.0 |

## Axe 1 : problèmes rencontrés

- Archive du test scellé du 16 décembre perdue ; rescellement proposé (D13).
- Poids ImageNet de MobileNetV3 inaccessibles depuis l'environnement de calcul jusqu'au 19 décembre ; la branche image a d'abord été mesurée sans préentraînement.
- Sur le corpus synthétique, la branche texte sépare parfaitement les classes : la règle de fusion donne un poids nul à l'image, ce qui ne dit rien des vrais mémoires.

## 17 déc. 2026 · Sous-axe 1.3 · Porte G3 (décision de repli)
- YOLOv8n entraîné sur le lot synthétique 1.1 « lot60b » (60 couvertures + 60 scans simulés, 84/18/18 images, découpage par document source).
- mAP@0,5 : val 1,000 ; test 1,000 (mAP@0,5:0,95 : 0,898 / 0,908). Seuil de repli 0,20 : **repli non déclenché**.
- Limite : données synthétiques régulières ; à confirmer sur des pages réelles annotées. Détail : `ai-service/axe1/docs/1_3_detection/repli_detection.md`.
