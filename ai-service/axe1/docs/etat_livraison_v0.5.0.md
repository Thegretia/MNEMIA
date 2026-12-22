# État de l'axe 1 au 17 décembre 2026

Version livrée : v0.5.0, gelée sur le corpus synthétique. Ce document décrit ce qui est terminé, ce qui reste à faire et le protocole des étapes finales. Les valeurs citées viennent des fichiers de `resultats/`.

## 1 Ce qui est terminé

- Corpus synthétique de 572 documents, doublons regroupés avant découpage, test scellé de 82 documents archivé, empreinte SHA-256 publiée dans `sous_axe_1_1_corpus/scelle/`.
- Choix de modèles mesurés et consignés dans `docs/journal_decisions.md` : classification par TF-IDF et pixels avec régression logistique, détection par heuristique de mise en page, OCR Tesseract avec normalisation du fond, marge de recadrage de 0,005.
- Pipeline intégré produisant `predictions.json`, `extraction.json` et `catalogue.csv`, validés par schémas.
- Mesures en validation : rappel de 1,00 hors pli (O1), mAP à IoU 0,5 de 0,974 (O2), 0,951 de champs exacts de bout en bout (O3), 0,303 s de calcul par page sans GPU (O5, n = 98).
- Guide d'intégration pour les axes 2 et 3 : `docs/guide_integration_axes_2_3.md`.

## 2 Ce qui reste à faire

| Étape | Condition | Responsable |
|---|---|---|
| Promotion de v0.5.0 au registre | décision d'une personne nommée | responsable technique |
| Tag `v0.5.0` | commit de livraison poussé | équipe de l'axe 1 |
| Ouverture unique du test scellé sur v0.5.0 figée | autorisation écrite du responsable technique et empreinte de l'archive identique à celle publiée | responsable technique |
| Rapport final avec les mesures du test scellé | résultats de l'ouverture | équipe de l'axe 1 |
| Rejeu de l'installation sur une machine vierge | procédure du guide d'intégration | équipe de l'axe 1 |

## 3 Protocole des étapes finales

Le test scellé sert à mesurer, jamais à entraîner ni à régler. Aucun modèle n'est entraîné ni ajusté sur ses documents : ils ne doivent apparaître ni dans l'entraînement, ni dans la validation croisée, ni dans le choix des seuils. Ouvert une fois, il ne peut plus servir de test non biaisé. Si une correction de modèle s'impose après son ouverture, elle se mesure sur un nouveau lot scellé, dont l'empreinte est publiée avant que les modèles ne le voient.

Les vrais mémoires du Drive ne font pas partie du test scellé synthétique. Ils forment un jeu distinct :

1. accord écrit de l'enseignante couvrant le traitement hors du stockage du département, l'indexation du texte intégral et la conservation ;
2. dédoublonnage avant tout découpage, puis partage entre un lot de développement et un second lot scellé, avec empreinte publiée avant annotation ;
3. évaluation du lot scellé réel une seule fois, sur une version figée ;
4. modification des poids uniquement par la boucle contrôlée : file de vérification, corrections versionnées, réentraînement planifié par script, promotion seulement si le nouveau modèle bat l'ancien sur le jeu de référence figé et sans régression, retour arrière possible.

## 4 Limites connues

- Le corpus est synthétique : les résultats ne garantissent rien sur de vrais mémoires. Un rappel de 1,00 montre surtout que la tâche est facile sur ce corpus.
- L'heuristique de détection est taillée pour les gabarits du générateur.
- O1, O2, O3 et O5 ne sont pas encore mesurés sur le test scellé.
- La recherche par page n'est pas fournie par l'axe 1.
- Les poids du GRU et de MobileNetV3 ne sont pas dans le dépôt.

