# Fiche de données du corpus synthétique v1

## 1 Nature et motivation

Le corpus est entièrement synthétique. Il sert à développer et à mesurer la chaîne de l'axe 1 (classification mémoire ou autre document, détection des quatre zones de couverture, extraction des champs) sans manipuler de document réel ni de donnée personnelle. Aucune conclusion tirée de ce corpus ne vaut pour des mémoires réels sans nouvelle mesure sur des données réelles.

## 2 Composition

| Élément | Valeur |
|---|---|
| Documents générés | 560 originaux et 12 doublons injectés, soit 572 documents |
| Pages | 2 290 |
| Groupes après détection des doublons | 560 |
| Classes | memoire (proportion 0,5) et autre (rapport de stage, polycopié, article, projet tutoré) |
| Type de PDF | numérique (couche texte) ou scan simulé (proportion 0,4) |
| Années | 2008 à 2026 |
| Pages par document | 3 à 5 |
| Résumé | présent dans 80 % des mémoires |
| Établissement | « Université de Démonstration MNEMIA », fictif |

Les noms de personnes sont fabriqués par assemblage de syllabes (`sous_axe_1_1_corpus/contenu.py`) et ne proviennent d'aucune liste de personnes réelles.

## 3 Processus de génération

1. Contenu textuel tiré avec la graine globale 20261216 (`configs/axe1.yaml`).
2. Rendu PDF numérique par ReportLab, puis rendu des pages en images par pypdfium2 à 150 dpi.
3. Scans simulés à 200 dpi : rotation de -2 à 2 degrés, flou gaussien de rayon 0 à 1,3, bruit d'écart-type 2 à 14, contraste de 0,65 à 1,05, luminosité de 0,9 à 1,1, ombre latérale jusqu'à 25 %, compression JPEG de qualité 35 à 85, puis assemblage en PDF image sans couche texte.
4. Vérité terrain écrite au moment de la génération : boîtes des quatre zones en pixels de l'image de page, champs textuels, page du résumé (`annotations.json`).
5. Doublons injectés : 12 documents re-rendus à partir du même contenu avec une autre dégradation ou un autre type de PDF. Leur liste est conservée à part (`caches/doublons_injectes_verite.json`) et ne sert qu'à mesurer la détection des doublons.

Durée de génération mesurée : 3 min 22 s sur 4 cœurs CPU.

## 4 Découpage

1. Détection des doublons avant tout découpage, par la distance de texte de couverture (seuil 0,0482, voir le journal de décisions, décision D1). Les groupes de doublons ne sont jamais séparés.
2. Test scellé : environ 15 % des groupes, tirés par StratifiedGroupKFold sur la strate classe x type de PDF ; 82 documents (autre numérique 26, autre scan 18, mémoire numérique 22, mémoire scan 16). Archive tar déterministe ; son empreinte SHA-256 est publiée dans `sous_axe_1_1_corpus/scelle/test_scelle_v1.sha256` :
   `766953742b59c4b78a8e9a5399743b142ead41ea8fec15768d7139129dcfa47f`. Les fichiers du test sont retirés physiquement du corpus de travail.
3. Développement : 490 documents (153, 111, 134 et 92 dans le même ordre de strates), en 5 plis groupés et stratifiés d'environ 98 documents. Le pli 0 sert de validation pour la détection et l'extraction.
4. Découpage temporel de diagnostic : entraînement avant 2021 (331 documents), validation à partir de 2021 (159 documents).

La fonction `verifier_absence_fuite` (`sous_axe_1_1_corpus/decoupage.py`) contrôle qu'aucun groupe ni aucun identifiant n'apparaît de deux côtés d'un découpage ; elle est appelée à chaque construction.

## 5 Stockage et confidentialité

Les PDF, les images et les manifestes du corpus ne sont pas versionnés : ils sont écrits dans le dossier désigné par la variable `MNEMIA_AXE1_DONNEES` (par défaut `data/axe1`, exclu de Git). Le dépôt ne contient que le code qui les régénère à l'identique, les empreintes publiées et les résultats agrégés. Pour un corpus réel, la même règle s'applique avec un stockage du département à accès contrôlé et un manifeste de hachages ; l'indexation du texte intégral et la durée de conservation doivent être couvertes par écrit avec l'enseignante responsable avant toute collecte. Cette fiche ne constitue pas un avis juridique.

## 6 Limites connues

1. Les gabarits de couverture sont peu nombreux : un détecteur ou une heuristique réglés sur eux peuvent ne pas se transférer à des couvertures réelles.
2. La classification texte est triviale sur ce corpus (AUC de 1,0 pour TF-IDF) : le vocabulaire des couvertures de mémoire est très distinct de celui des autres documents.
3. Les dégradations de scan sont tirées dans des intervalles choisis a priori, sans calibrage sur de vrais scans du département.
4. Le test scellé contient 38 mémoires : l'intervalle de confiance du rappel O1 reste large.
