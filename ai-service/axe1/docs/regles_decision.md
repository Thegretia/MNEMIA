# Règles de décision préenregistrées de l'axe 1

Ce document est versionné avant l'exécution des expériences de sélection. Son commit précède ceux qui ajoutent les résultats ; l'historique Git en fait foi. Toute modification ultérieure d'une règle doit être consignée dans le journal de décisions avec sa raison, et la comparaison concernée doit être relancée.

## 1 Principes communs

Toutes les options d'une même décision sont évaluées sur les mêmes documents, les mêmes plis et les mêmes graines. Le jeu de test scellé n'intervient dans aucune décision. Le seuil de signification est fixé à 0,05 ; lorsqu'une décision compare plusieurs options à une référence, les p-valeurs sont corrigées par la méthode de Holm.

Si l'écart entre deux options n'est pas significatif, l'option la plus simple et la plus rapide est retenue. L'ordre de simplicité est déclaré ci-dessous pour chaque décision, avant de voir les résultats.

Chaque performance publiée est accompagnée de son incertitude (écart-type, intervalle de confiance à 95 % ou intervalle bootstrap) et de l'effectif sur lequel elle repose.

## 2 Seuil de détection des doublons

Distance : moyenne, sur les pages, de la distance de Hamming normalisée entre empreintes dHash 16 x 16. Le seuil est le milieu de l'écart entre la plus grande distance d'une paire injectée et la plus petite distance d'une paire distincte. En cas de chevauchement, on retient la plus grande distance injectée, choix qui fusionne des groupes plutôt que de laisser passer un doublon.

## 3 Prétraitement des scans pour l'OCR

Métrique : taux d'erreur caractères (CER) de Tesseract par page, sur un échantillon de pages scannées du développement. Ordre de simplicité : aucun, otsu, fond, median_otsu, fond_otsu, redressement_otsu, redressement_fond_otsu, redressement_median_otsu, adaptatif.

Amendement du 16 décembre 2026, avant toute mesure de cette expérience : ajout des variantes fond, fond_otsu et redressement_fond_otsu (division par le fond estimé). Raison : lors de la détection des doublons, Tesseract a rendu un texte vide sur 4 couvertures scannées ombrées, et la normalisation du fond a rétabli la lecture des 4. La règle de décision est inchangée.

Règle : parmi les variantes dont le CER est significativement plus bas que celui de « aucun » (test des rangs signés de Wilcoxon apparié par page, correction de Holm), on retient celle de CER moyen le plus bas. Si aucune ne l'est, on retient « aucun ».

Amendement du 16 décembre 2026, après l'échantillon d'exploration (50 documents, 66 pages) et avant l'échantillon de confirmation. Constats : (a) l'implémentation initiale utilisait un test bilatéral et le signe de la moyenne, ce qui pouvait retenir une variante meilleure en moyenne mais plus mauvaise sur la majorité des pages ; elle est corrigée en test unilatéral, conformément au texte de la règle ; (b) le test des rangs signés ignore l'amplitude des écarts, alors que l'enjeu principal est d'éviter les pages illisibles (CER supérieur à 0,5). Appliquée à l'exploration, la règle d'origine retient « aucun » ; cette décision est conservée pour l'exploration et publiée.

Règle de confirmation : sur un second échantillon de 50 documents scannés du développement, disjoint du premier et tiré avec la graine globale + 1, on teste une seule hypothèse suggérée par l'exploration, « fond » contre « aucun », par un test de permutation unilatéral sur la moyenne des différences de CER par page (10 000 permutations, alpha 0,05, sans correction puisqu'il n'y a qu'un test). Si le test est significatif, « fond » devient le prétraitement par défaut ; sinon « aucun » est conservé.

## 4 Branches de classification

Protocole : validation croisée stratifiée groupée à 5 plis sur le développement, répétée avec 3 graines, soit 15 mesures appariées par modèle. Métrique principale : aire sous la courbe ROC (AUC) sur la partie tenue à l'écart de chaque pli. Test : t corrigé de Nadeau et Bengio sur les 15 différences appariées (rapport test sur entraînement égal à 1/4).

Ordre de simplicité, du plus simple au plus complexe : régression logistique sur TF-IDF (texte), régression logistique sur pixels réduits (image), GRU (texte), MobileNetV3-Small (image).

Règles :

1. Branche texte : le GRU n'est retenu pour le pipeline que s'il dépasse significativement la régression logistique TF-IDF ; sinon la régression logistique est retenue.
2. Branche image : MobileNetV3-Small n'est retenu que s'il dépasse significativement la régression logistique sur pixels ; sinon la régression logistique est retenue.
3. Les modèles imposés par le plan (MobileNetV3 et GRU) sont livrés et mesurés dans tous les cas ; la règle décide seulement de ce que le pipeline utilise par défaut.

Une courbe d'apprentissage (25 %, 50 % et 100 % de l'entraînement de chaque pli) et un découpage temporel (entraînement avant 2021, validation à partir de 2021) sont mesurés à titre de diagnostic ; ils n'entrent pas dans la règle.

Amendement du 19 décembre 2026, pour la version v1.0 seulement, décidé par LINAMOU Guy Aristide, responsable de l'axe 1 (entrée D18) : le pipeline de v1.0 utilise la paire du plan, GRU pour le texte et MobileNetV3-Large en transfert ImageNet pour l'image, au lieu de la paire désignée par les règles 1 et 2. Raison : l'énoncé exige ces deux modèles fusionnés dans le pipeline livré, et aucune perte n'a été mesurée (GRU contre TF-IDF, p = 1,0 ; transfert contre pixels, différence de 0,034 en faveur du transfert, p = 0,079). Les règles 1 et 2 restent la règle de sélection pour toute version ultérieure ; la paire de la règle reste publiée (v0.5.0) et sert de retour arrière.

## 5 Fusion des scores et seuil

Le poids w de la moyenne pondérée w x score_image + (1 - w) x score_texte est choisi sur la grille 0 ; 0,1 ; ... ; 1 en maximisant l'AUC des prédictions hors pli du développement. Le seuil est le plus haut seuil qui atteint un rappel de 0,90 sur ces mêmes prédictions hors pli ; la marge par rapport à l'objectif O1 (0,85) absorbe une partie de l'écart attendu entre développement et test.

Amendement du 16 décembre 2026, après la validation croisée et sans accès au test : appliquée à la lettre, la formule « plus haut seuil atteignant un rappel de 0,90 » rejette 10 % des mémoires même quand les scores hors pli séparent parfaitement les classes, puisqu'elle s'arrête au premier seuil qui atteint 0,90. Le seuil devient : parmi les seuils de rappel au moins égal à 0,90 et de précision maximale, le plus bas ; il est placé au milieu de l'intervalle qui le sépare du score immédiatement inférieur. L'intention de la règle, maximiser la précision sous contrainte de rappel, est inchangée.

Ordre de simplicité : meilleure branche seule, moyenne pondérée, empilement par régression logistique. La fusion n'est retenue que si elle dépasse significativement la meilleure branche seule (test t corrigé sur l'AUC, 15 mesures).

## 6 Détection des quatre zones

Protocole : entraînement sur le pli d'entraînement, mesure sur le pli de validation (couvertures de la classe mémoire). YOLOv8n est entraîné avec 3 graines ; les méthodes déterministes sont mesurées une fois. Métrique : mAP à IoU 0,5 calculée par notre implémentation (interpolation sur tous les points).

Ordre de simplicité : zones fixes (boîte médiane par classe), heuristique de mise en page sur le texte, YOLOv8n.

Règle : une méthode plus complexe est retenue seulement si l'intervalle bootstrap apparié à 95 % (2 000 rééchantillonnages des images) de la différence de mAP avec la méthode plus simple exclut zéro. Comme YOLOv8n est sous AGPL-3.0, il doit en plus dépasser significativement la meilleure méthode sous licence permissive pour être retenu par défaut.

Précision du 16 décembre 2026, avant l'entraînement de YOLOv8n : pour YOLOv8n, la condition doit être remplie pour au moins 2 graines sur 3 ; le modèle livré est alors celui de la graine médiane en mAP. Les poids sont ceux de la dernière époque, sans sélection sur le pli de validation. Le nombre d'époques (30) et la taille d'image (512) sont imposés par le budget de calcul CPU et ne sont pas réglés.

Réduction du 16 décembre 2026, avant tout résultat de YOLOv8n : la première époque de la graine 11 à 512 pixels n'était pas terminée après 10 minutes, et une mesure sur 20 % des images d'entraînement donne environ 18 s par lot de 16 images, soit environ 3,6 min par époque, 1 h 50 par graine et plus de 5 h pour les 3 graines, contre un budget de 2 h (section 9). Le run interrompu n'a produit aucun poids ni aucune mesure. Le protocole réduit est fixé à 20 époques et 320 pixels (environ 30 min par graine d'après la même mesure). Les 3 graines et la règle de décision sont inchangées. Cette réduction défavorise YOLOv8n par rapport à un entraînement complet ; une conclusion défavorable à YOLOv8n vaut pour ce budget de calcul seulement.

## 7 Moteur OCR

Métrique principale : CER sur les zones et la page de résumé des mémoires scannés du développement ; métriques secondaires : exactitude des champs et temps CPU par page. Ordre de simplicité : Tesseract, puis EasyOCR.

Règle : EasyOCR n'est retenu que si son CER est significativement plus bas (Wilcoxon apparié, alpha 0,05) et si son temps par page reste sous 30 s sans GPU.

## 8 Marge de recadrage des zones

Ajout du 16 décembre 2026, avant toute mesure d'extraction. Grille : 0 ; 0,005 ; 0,01 de la hauteur de page, ajoutée de chaque côté de la boîte. Protocole : boîtes vraies, Tesseract avec le prétraitement retenu pour les scans, couche texte pour les PDF numériques, sur tous les mémoires du développement. Critère : part des quatre champs de couverture exactement corrects. Ordre de simplicité : 0, 0,005, 0,01. Règle : la marge de meilleure exactitude est retenue seulement si un test de McNemar apparié par champ contre la marge 0 donne p inférieur à 0,05 ; sinon la marge 0 est retenue.

## 9 Bornes de temps

| Expérience | Budget maximal de calcul |
|---|---|
| Génération du corpus et scellement | 30 min |
| Prétraitement OCR | 30 min |
| Classification (15 exécutions par modèle et courbe d'apprentissage) | 2 h |
| Détection YOLOv8n (3 graines) | 2 h |
| Comparaison OCR | 1 h |

Une expérience qui dépasse son budget est arrêtée ; le protocole réduit effectivement exécuté est décrit dans le journal de décisions.

## 10 Remise à l'endroit des pages tournées

Ajout du 19 décembre 2026, avant toute mesure. Contexte : sur les vrais mémoires, des couvertures photographiées ou scannées sont tournées de 90 degrés, et Tesseract n'y lit rien. Option évaluée : détection d'orientation de Tesseract (OSD, `--psm 0`) puis rotation de la page avant la classification, la détection et l'OCR, pour les PDF scannés seulement. Référence : aucune rotation (version figée v0.5.0).

Protocole : 40 couvertures de mémoires scannés du développement synthétique, tirées avec la graine globale + 2, chacune présentée sous les quatre rotations 0, 90, 180 et 270 degrés, soit 160 images. Le seuil de confiance de l'OSD est fixé à 2,0 avant la mesure et n'est pas réglé ; la courbe selon le seuil est publiée à titre descriptif seulement.

Critères, mesurés au seuil fixé : (a) part des images tournées (90, 180, 270) remises exactement à l'endroit ; (b) part des images droites (0) tournées à tort ; (c) temps CPU ajouté par page.

Règle : la remise à l'endroit entre dans un candidat de version si la borne basse de l'intervalle de Wilson à 95 % de (a) dépasse 0,90, si la borne haute de l'intervalle de Wilson à 95 % de (b) reste sous 0,10, et si (c) reste sous 2 s par page. Sinon la version figée reste sans rotation. Son effet sur les vrais mémoires est mesuré ensuite sur leur partie développement, sans modifier ce seuil.

Budget : 30 min de calcul.

Amendement du 19 décembre 2026, après l'échantillon d'exploration et avant tout autre mesure. Constat sur l'exploration (40 documents, 160 images, `resultats/1_4_extraction/orientation_osd.json`) : quand l'OSD rend une estimation (152 images sur 160), elle est exacte dans tous les cas, mais sa confiance reste souvent sous 2,0 ; au seuil fixé, 80,0 % des images tournées sont remises à l'endroit (Wilson 0,720 à 0,862) et aucune image droite n'est tournée à tort (Wilson 0 à 0,088). La règle n'est pas satisfaite : la décision d'exploration est « sans rotation » et elle est publiée. Hypothèse suggérée par l'exploration : un seuil de 0,5. Règle de confirmation : sur 40 autres couvertures de mémoires scannés du développement, disjointes des premières et tirées avec la graine globale + 3, mêmes quatre rotations, mêmes critères (a), (b) et (c), seuil 0,5 fixé ici. Si les trois critères sont remplis, la remise à l'endroit avec le seuil 0,5 entre dans un candidat de version ; sinon, rien ne change. Aucun autre seuil n'est essayé.
