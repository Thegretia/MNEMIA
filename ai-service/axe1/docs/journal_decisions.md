# Journal de décisions de l'axe 1

Chaque entrée donne le contexte, les options comparées, le critère, le résultat chiffré avec son incertitude et son effectif, le choix, l'alternative écartée et la raison. Les règles appliquées sont celles de `regles_decision.md`, commitées avant les mesures ; les écarts à ces règles sont signalés comme tels. Toutes les valeurs proviennent des fichiers de `resultats/`, produits par les scripts du dépôt le 16 décembre 2026. Aucune décision n'utilise le test scellé.

## D1 Signature de détection des doublons

Contexte : les doublons doivent être regroupés avant tout découpage pour qu'un même document ne figure pas des deux côtés. Douze doublons ont été injectés (même contenu, autre rendu ou autre dégradation).

Options : dHash 16 x 16 moyen sur les pages (règle préenregistrée), densité d'encre par bandes, texte de couverture (couche texte ou OCR après normalisation du fond).

Critère : séparation complète entre la plus grande distance d'une paire injectée et la plus petite distance d'une paire distincte.

| Signature | Paires distinctes comparées | Distance maximale injectée | Distance minimale distincte | Paires distinctes sous le maximum injecté |
|---|---|---|---|---|
| dHash | 54 410 | 0,6516 | 0,0234 | 51 442 |
| Densité d'encre | 54 410 | 0,8599 | 0,0155 | 41 346 |
| Texte de couverture | 163 294 | 0,0213 | 0,0750 | 0 |

Choix : texte de couverture, seuil 0,0482 (milieu de l'écart), 560 groupes pour 572 documents.

Écart à la règle préenregistrée : la règle prévoyait dHash et, en cas de chevauchement, le seuil égal à la plus grande distance injectée. Appliquée à la lettre, elle aurait fusionné 51 442 paires distinctes en groupes, ce qui rend le découpage impossible. Le changement de signature a été décidé après avoir vu le chevauchement de dHash, sur les seules données du corpus de travail et avant tout découpage ; il ne touche aucune mesure de performance. Alternative écartée : dHash, inapte à reconnaître un même document re-rendu sous une autre dégradation ou un autre type de PDF.

## D2 Découpage et test scellé

Contexte : plan collectif (test scellé ouvert le 20 décembre 2026) et règle d'absence de fuite.

Choix : test scellé d'environ 15 % des groupes, stratifié par classe x type de PDF (82 documents dont 38 mémoires) ; développement de 490 documents en 5 plis groupés stratifiés ; découpage temporel de diagnostic à 2021 (331 et 159 documents). Empreinte publiée : `055aa314671a6f0b9f9ec68d7827538cca9b63c10adc18266f0a1d9a16de62e9`. Contrôle automatique d'absence de fuite à chaque construction.

Alternative écartée : découpage aléatoire par document, qui placerait des doublons des deux côtés.

## D3 Prétraitement des scans avant OCR

Contexte : tâche J1 et J4 de LINAMOU Guy Aristide. Tesseract rendait un texte vide sur 4 couvertures ombrées pendant D1.

Options : neuf variantes, de « aucun » à « adaptatif » (section 3 des règles).

Critère : CER de Tesseract par page, test unilatéral contre « aucun ».

Exploration, 50 documents et 66 pages scannées du développement :

| Variante | CER moyen | Intervalle à 95 % | Pages de CER supérieur à 0,5 | p unilatérale (permutation) | p de Holm |
|---|---|---|---|---|---|
| aucun | 0,2376 | 0,0496 à 0,4255 | 9,1 % | sans objet | sans objet |
| fond | 0,0212 | 0,0116 à 0,0308 | 0 % | 0,016 | 0,128 |

Avec la correction de Holm sur huit variantes, aucune n'est significative : la règle d'origine retient « aucun » pour l'exploration, et cette décision est publiée. Un amendement daté et commité avant le second échantillon a fixé une confirmation sur une seule hypothèse.

Confirmation, 50 autres documents et 67 pages :

| Variante | CER moyen | Intervalle à 95 % | CER médian | Pages de CER supérieur à 0,5 | Temps CPU par page |
|---|---|---|---|---|---|
| aucun | 0,2127 | -0,0014 à 0,4268 | 0,0031 | 7,5 % | 0,31 s |
| fond | 0,0157 | 0,0076 à 0,0238 | 0,0029 | 0 % | 0,48 s |

Test de permutation unilatéral : p = 0,0058. Choix : « fond » (division par un flou gaussien de sigma 25). L'intervalle de Student de « aucun » déborde sous zéro parce que la distribution est très asymétrique (quelques pages illisibles) ; la médiane est donnée pour cette raison. Alternative écartée : « aucun », moins coûteux de 0,17 s par page mais avec 7,5 % de pages illisibles.

Figure 2 : CER moyen par variante sur l'échantillon d'exploration.

## D4 Lisibilité des scans

Contexte : tâche J1 et J2. Mesure descriptive, sans choix de modèle.

Résultat sur les pages scannées du développement (831 pages, dont 133 avec transcription de référence) : 94,7 % des pages exploitables (CER au plus 0,10) avec le prétraitement « fond », contre 86,5 % sans. La netteté (variance du laplacien) n'est pas significativement corrélée au CER (rho de Spearman -0,15, p = 0,08 sans prétraitement ; -0,16, p = 0,07 avec) ; le contraste non plus (p supérieur à 0,6). Erreur absolue d'estimation de l'inclinaison : médiane 0,063 degré, 90e centile 0,124 degré.

Conséquence : la netteté ne sert pas de filtre automatique de qualité ; la file de vérification humaine repose sur la confiance de l'OCR.

## D5 Branches de classification

Protocole : validation croisée stratifiée groupée à 5 plis, 3 graines, 15 mesures appariées ; test t corrigé de Nadeau et Bengio.

| Modèle | AUC moyenne (écart-type), n = 15 | AUC temporelle | AUC à 25 %, 50 %, 100 % de l'entraînement | Inférence par document |
|---|---|---|---|---|
| TF-IDF + régression logistique | 1,000 (0,000) | 1,000 | 1,000 ; 1,000 ; 1,000 | 0,14 ms |
| GRU bidirectionnel | 1,000 (0,000) | 1,000 | 1,000 ; 1,000 ; 1,000 | 0,46 ms |
| Pixels 48 x 34 + régression logistique | 0,856 (0,029) | 0,810 | 0,723 ; 0,805 ; 0,856 | 0,23 ms |
| MobileNetV3-Small sans préentraînement | 0,583 (0,070) | 0,572 | 0,488 ; 0,513 ; 0,583 | 1,60 ms |

Comparaisons : GRU contre TF-IDF, différence 0, p = 1,0 ; MobileNetV3 contre pixels, différence -0,273, t = -7,73, p = 2 x 10^-6.

Choix : branche texte TF-IDF + régression logistique, branche image pixels + régression logistique. Alternatives écartées : GRU (pas meilleur, plus lent) et MobileNetV3-Small (significativement moins bon). Les deux modèles du plan sont livrés et mesurés.

Limites : l'AUC de 1,0 de la branche texte montre que la tâche est triviale sur ce corpus ; elle ne dit rien des mémoires réels. MobileNetV3 est entraîné sans poids ImageNet (hôte refusé par le réseau) ; la courbe d'apprentissage croissante indique un manque de données plutôt qu'un plafond.

Figure 1 : courbe d'apprentissage des quatre modèles.

## D6 Fusion et seuil

Options : meilleure branche seule, moyenne pondérée (poids sur une grille de 0,1), empilement par régression logistique ; pour chaque paire (règle et plan).

Résultat : AUC 1,0 pour les trois options, différence 0, p = 1,0. Choix : branche seule, la plus simple. Poids de l'image réglé à 0.

Seuil (après l'amendement du 16 décembre 2026, commité avant tout accès au test) : 0,5095 pour la paire de la règle, 0,5019 pour la paire du plan. Hors pli : rappel 1,0 et précision 1,0 (226 mémoires, 264 autres documents), également en réglage imbriqué. Sans l'amendement, la formule littérale aurait rejeté 10 % des mémoires malgré une séparation parfaite.

Repli image seule, quand un document n'a pas de texte exploitable : seuil 0,0821 pour pixels + RL (rappel 0,903, précision 0,644 hors pli) ; seuil 0,2819 pour MobileNetV3 (rappel 0,991, précision 0,471).

## D7 Marge de recadrage des zones

Options : 0, 0,005 et 0,01 de la hauteur de page. Critère : champs de couverture exactement corrects, boîtes vraies, 226 mémoires et 904 champs.

| Marge | Champs exacts |
|---|---|
| 0 | 0,925 |
| 0,005 | 0,979 |
| 0,01 | 0,952 |

McNemar contre la marge 0 : 56 champs corrigés, 7 dégradés, p = 1,4 x 10^-10. Choix : 0,005. Alternative écartée : 0, qui coupe des jambages et des accents en bord de boîte. Les intervalles de la figure 3 (Wilson) traitent les champs comme indépendants alors qu'ils sont groupés par document ; ils sont donc un peu trop étroits.

Figure 3 : exactitude des champs selon la marge.

## D8 Protocole de YOLOv8n réduit au budget

Contexte : la première époque à 512 pixels n'était pas terminée après 10 minutes ; environ 18 s par lot de 16 images, soit plus de 5 h pour 3 graines contre 2 h de budget. Le calcul n'occupait qu'un cœur par processus.

Choix : 20 époques à 320 pixels, 3 graines entraînées en parallèle (un processus par graine), règle de décision inchangée. Amendement commité avant tout résultat de YOLOv8n. Alternative écartée : protocole complet, hors budget.

## D9 Moteur OCR

Contexte : tâche J4. Options : Tesseract 5.3.4 (fra, psm 6) et EasyOCR 1.7.2 (fr, CPU), dans l'ordre de simplicité. Protocole : boîtes vraies, marge 0,005, prétraitement « fond », 92 mémoires scannés du développement (460 champs).

| Moteur | CER moyen par document, n = 92 | Intervalle à 95 % | Champs exacts, n = 460 | Temps CPU par page |
|---|---|---|---|---|
| Tesseract | 0,0087 | 0,0010 à 0,0164 | 0,928 | 0,44 s (écart-type 0,14) |
| EasyOCR | 0,0601 | 0,0395 à 0,0807 | 0,743 | 10,11 s (écart-type 3,51) |

Wilcoxon unilatéral (EasyOCR inférieur à Tesseract) : p = 1,0. Choix : Tesseract. Alternative écartée : EasyOCR, à la fois moins précis et 23 fois plus coûteux en CPU sur ce corpus. Le sens inverse (Tesseract meilleur) n'a pas été testé formellement, la règle ne le prévoyant pas ; l'écart est donné à titre descriptif.

Budget : 1 h prévu, 1 h 03 min mesuré (63 min de temps réel, dont l'essentiel pour EasyOCR), parce que l'entraînement de YOLOv8n a été lancé en parallèle. L'expérience a été menée à son terme ; le dépassement est signalé ici.

## D10 Détecteur de zones

Contexte : objectif O2, mAP@0,5 d'au moins 0,40 sur les quatre zones de couverture.

Options : zones fixes, heuristique sur la mise en page, YOLOv8n (graines 11, 22 et 33, 20 époques à 320 pixels).

Critère : règle écrite avant les résultats dans regles_decision.md. YOLOv8n n'est retenu que si l'intervalle bootstrap à 95 % de sa différence avec la meilleure méthode simple exclut zéro.

Résultat : sur 45 couvertures de validation, zones fixes 0,132, heuristique 0,974 (IC 0,926 à 1,0), YOLOv8n 0,998 à 1,0 selon la graine. Différence YOLOv8n moins heuristique d'environ 0,025, borne basse de l'IC entre -0,0011 et 0,0 : zéro n'est pas exclu.

Choix : heuristique, 0,136 s par page sans GPU, aucune dépendance sous AGPL-3.0.

Alternative écartée : YOLOv8n, gain non significatif, licence AGPL-3.0 et entraînement d'environ 4 150 s par graine. Il reste le candidat si l'heuristique échoue sur des gabarits réels.

## D11 Validation de bout en bout

Contexte : O3 n'avait été mesuré qu'avec les boîtes vraies (D7).

Mesure : heuristique, Tesseract, prétraitement « fond », marge 0,005, sur 45 mémoires et 225 champs du pli de validation.

Résultat : 0,951 de champs exacts, IC bootstrap par document 0,916 à 0,982 ; 0,985 sur les PDF numériques et 0,900 sur les scans ; 0,17 s CPU par page en moyenne. Les recadrages prédits restent lisibles à 89 % au moins (année sur scans, n = 18).

Choix : la chaîne est gelée telle quelle pour la version v0.5.0. Aucun réglage supplémentaire n'est fait à partir de ces chiffres.

## D12 Pages lues sur les vrais mémoires

Contexte : la chaîne rendait toutes les pages d'un PDF, alors qu'elle ne lit que la couverture et le résumé. Les vrais mémoires dépassent souvent cent pages.

Choix : rendu limité aux deux premières pages pour la classification et la détection, et recherche du résumé bornée aux dix premières pages (`pages_max_resume`). C'est une borne de calcul, pas un réglage.

Vérification : sur le corpus synthétique (au plus 5 pages), l'extraction de bout en bout donne la même exactitude avant et après le changement, 0,951 sur 225 champs, avec des résultats identiques champ par champ.

Risque : un résumé placé après la dixième page n'est pas trouvé. La part de résumés trouvés sera relevée sur la partie développement des vrais mémoires.

## D13 Rescellement du test synthétique

Contexte : l'archive scellée le 16 décembre (empreinte 055aa314671a6f0b9f9ec68d7827538cca9b63c10adc18266f0a1d9a16de62e9, 220 200 960 octets) est introuvable : elle n'est ni chez le responsable d'axe, ni chez LINAMOU, ni sur le Drive. Le test n'a jamais été ouvert. La recette exige une archive dont l'empreinte est publiée.

Mesures : deux régénérations du corpus avec la graine globale 20261216 ont donné la même sélection et la même taille d'archive, mais des empreintes différentes de l'originale et entre elles : 7c6db393…6a5c (ordinateur du responsable, 18 décembre, voir `validation_j1.md`) et 766953742b59c4b78a8e9a5399743b142ead41ea8fec15768d7139129dcfa47f (Colab, 19 décembre, code du 17 décembre, dates de création des PDF de scan non figées). Pour cette dernière : 572 documents, 82 dans le test, 490 dans le développement ; le test régénéré est égal au complément du développement d'origine et ne recoupe pas le développement ; dans `bilan_decoupage.json`, seule l'empreinte diffère. La trace est dans `resultats/1_1_corpus/rescellement_20261219.json`.

Choix : resceller avec l'empreinte de l'archive régénérée sur Colab, par décision du responsable d'axe prise en revue de la pull request qui publie ce changement. L'archive est conservée hors du dépôt, avec accès limité, et n'est plus régénérée : la sortie dépend des versions des bibliothèques de rendu. La recette se fait sur cette archive. Le commit qui publie l'empreinte précède toute évaluation sur le test.

Limites : l'identité octet pour octet des 82 documents avec ceux de l'archive d'origine n'est pas démontrée. La nouvelle empreinte n'existait pas au moment des entraînements ; la garantie que le test n'a servi à aucun réglage repose sur la disjonction des identifiants, sur les effectifs identiques et sur l'historique du dépôt, pas sur une preuve cryptographique antérieure. Deux régénérations sur deux machines ayant déjà donné deux empreintes, la reproductibilité de l'archive d'une machine à l'autre n'est pas acquise. L'archive de Colab contient les dates de sa propre génération (Pillow écrit CreationDate et ModDate avec l'heure courante) : son empreinte ne se reproduira pas, et seul le fichier conservé fait foi.

Alternative écartée : attendre la découverte de l'archive d'origine, qui bloquait la recette du 20 décembre.

Validation : D13 validée le 19 décembre 2026 par LINAMOU Guy Aristide, responsable de l'axe 1. L'archive qui fait foi est celle d'empreinte 766953742b59c4b78a8e9a5399743b142ead41ea8fec15768d7139129dcfa47f, conservée dans le dossier `scelle/` des données de l'axe sur le Drive ; elle est chiffrée avant l'ouverture unique du test.

## D14 Signature des quasi-copies sur les vrais mémoires

Contexte : premier passage de l'inventaire sur un sous-ensemble des vrais mémoires (133 PDF de 10 Mo au plus, 19 décembre 2026), avant toute annotation et sans regarder les prédictions. La signature de D1 est le texte de la page 1. Sur ce sous-ensemble, 24 PDF commencent par une page de dédicace de quelques mots (signature de 23 à 26 caractères). Leurs distances deux à deux sont proches du seuil de 0,0482 et le regroupement transitif a réuni 13 mémoires distincts en 2 groupes, dont 12 auraient été retirés comme quasi-copies. Le troisième groupe (2 scans dont la page de garde est identique à l'OCR, distance 0) est une vraie copie.

Mesure de contrôle sur le corpus synthétique régénéré avec la graine globale : longueur de la signature de la page 1, minimum 204 caractères sur les 335 PDF numériques, 197 sur un échantillon de 60 scans ; aucune signature sous 100 caractères.

Options : (a) garder D1 tel quel ; (b) exclure du regroupement approché les signatures de moins de 100 caractères ; (c) en plus de (b), prendre la signature sur la première page assez longue parmi les trois premières.

Critère : ne fusionner que des documents dont la couverture est réellement la même, sans laisser de doublon non détecté de part et d'autre du partage, et sans changer le résultat de D1 sur le synthétique.

Résultat sur le sous-ensemble : (a) 3 groupes, 12 documents retirés ; (b) 1 groupe, 1 document retiré, 24 documents sans signature exploitable ; (c) 1 groupe, 1 document retiré, 1 document sans signature exploitable. Sur le synthétique, (b) et (c) donnent les mêmes signatures que D1, toutes les pages 1 dépassant 100 caractères.

Choix : (c), paramètres `longueur_min_signature: 100` (environ la moitié du minimum synthétique) et `pages_max_signature: 3`. Alternative écartée : (b), qui laisse 24 documents hors de la détection des quasi-copies et donc un risque de fuite entre développement et lot scellé.

Limites : la longueur minimale n'est pas réglée, elle est fixée par rapport au minimum synthétique. Le partage et l'empreinte du lot scellé réel ne sont pas publiés tant que l'inventaire ne porte pas sur le corpus complet (extraits des premières pages préparés sur Colab pour les PDF de plus de 10 Mo).

## D15 Mémoires déposés en plusieurs fichiers

Contexte : annotation indépendante des 132 documents retenus après D14 (19 décembre 2026), faite sur les couvertures sans regarder les prédictions. 30 des 162 PDF natifs de l'index comptent 1 à 3 pages : ce sont des couvertures seules. À côté, des PDF longs commencent à la dédicace, sans couverture. L'annotateur a relié 18 mémoires présents en plusieurs fichiers (37 documents) : couverture seule et corps (15 cas), deux scans partiels, un même mémoire en natif et en scan photographié, un scan tourné de 90 degrés et sa version droite. La détection des quasi-copies ne relie aucun de ces cas : les signatures de couverture diffèrent ou manquent.

Mesure : sur le partage provisoire issu de D14 (graine 20261216, 40 % scellé), 11 des 18 mémoires ont des fichiers des deux côtés, développement et lot scellé.

Options : (a) garder le partage par groupe de copies ; (b) retirer les fichiers sans couverture ; (c) relier les fichiers d'un même mémoire par une table privée tenue par les annotateurs et tirer le partage par mémoire.

Critère : aucune page d'un même mémoire des deux côtés du partage, sans retirer de document utile à la classification.

Résultat : (a) 11 mémoires coupés ; (b) supprime la fuite pour les corps sans couverture mais pas pour les paires natif et scan ou scan tourné, et retire 32 documents ; (c) 0 mémoire coupé sur le même sous-ensemble (81 documents en développement, 51 dans le lot scellé, partage provisoire non publié), tous les documents restent.

Choix : (c). Le fichier privé `liens_memoire.csv` (colonnes `memoire`, `doc_id`, identifiants MNM seuls) est lu par l'inventaire, qui ajoute la colonne `memoire` au manifeste privé et publie le nombre de mémoires en plusieurs fichiers. Les quasi-copies restent retirées comme avant. Alternative écartée : (b), qui laisse des fuites et appauvrit le corpus.

Limites : les liens viennent d'une lecture humaine des couvertures et du texte liminaire ; un lien manqué reste une fuite possible. Les 188 images de `04_images` et les PDF de plus de 10 Mo ne sont pas encore reliés. La table sera relue par un second annotateur avant l'ouverture du lot scellé réel.

## D16 MobileNetV3 en transfert ImageNet

Contexte : l'énoncé exige MobileNetV3 en transfert ; D5 l'avait mesuré sans préentraînement, l'hôte des poids ImageNet étant refusé. Les poids ont été téléchargés le 19 décembre 2026.

Options : régression logistique sur pixels (référence de la règle 4.2) ; MobileNetV3-Large préentraîné sur ImageNet, vignette portrait 320 x 224, deux derniers blocs dégelés, 21 époques, taux 3 x 10^-4, réglage fixé avant la mesure (`comparaison_pli0_branches_image.json`).

Critère : règle 4.2, test t corrigé de Nadeau et Bengio sur 15 AUC appariées (5 plis x graines 11, 22, 33), alpha 0,05.

| Modèle | AUC moyenne (écart-type), n = 15 | IC à 95 % |
|---|---|---|
| Pixels + régression logistique | 0,856 (0,029) | 0,840 à 0,872 |
| MobileNetV3 standardisé et augmenté, sans ImageNet | 0,867 (0,028) | 0,852 à 0,883 |
| MobileNetV3-Large en transfert ImageNet | 0,890 (0,032) | 0,872 à 0,908 |

Comparaisons : transfert contre pixels, différence 0,034, t = 1,89, p = 0,079 ; transfert contre la variante sans ImageNet, différence 0,023, p = 0,378.

Contrôle des données : le corpus a été régénéré pour cette mesure. Les 490 documents et les plis sont ceux de l'index du classifieur ; l'AUC de pixels + régression logistique, remesurée sur ce corpus, est identique sur les 15 mesures à celle d'`executions.csv`.

Choix par la règle : pixels + régression logistique reste la branche image par défaut ; le transfert ImageNet est livré et mesuré (`resultats/1_2_classification/transfert_imagenet_20261219.json`). Fusion avec le GRU (règle 5) : poids de l'image 0, la branche texte séparant parfaitement les classes ; en image seule, au rappel de réglage 0,90, la précision hors pli est de 0,667 (204 vrais positifs, 102 faux positifs).

Limite : l'écart n'est pas significatif avec 15 mesures sur un corpus synthétique ; il ne dit rien des vrais mémoires, où la branche texte dépend de l'OCR.

## D17 Remise à l'endroit des pages tournées

Contexte : sur les vrais mémoires, des couvertures photographiées ou scannées sont tournées de 90 degrés et Tesseract n'y lit rien. Règle 10 écrite avant la mesure.

Exploration (40 couvertures de mémoires scannés, 4 rotations, 160 images, seuil 2,0) : estimation exacte chaque fois qu'elle existe (152 images sur 160), mais 80,0 % seulement des images tournées remises à l'endroit (Wilson 0,720 à 0,862), aucune image droite tournée à tort (Wilson 0 à 0,088). Règle non satisfaite ; amendement commité avant la confirmation, seuil 0,5.

Confirmation (40 autres couvertures, graine globale + 3, seuil 0,5) : 97,5 % des images tournées remises à l'endroit (Wilson 0,929 à 0,991), aucune image droite tournée à tort (Wilson 0 à 0,088), 0,19 s de CPU ajoutées par page en moyenne (0,33 s au plus).

Choix : la remise à l'endroit au seuil 0,5 entre dans les candidats de version v1.0 (composant `orientation` de l'extraction). La version figée v0.5.0 reste inchangée. Alternative écartée : aucune rotation, qui laisse illisibles les pages tournées.

Limite : mesurée sur des rotations exactes de scans synthétiques ; les photographies de vrais mémoires ajoutent perspective et éclairage inégal, à mesurer sur leur partie développement.

## D18 Contenu de la version v1.0

Contexte : v0.5.0 utilise TF-IDF et pixels, désignés par les règles 1 et 2 de la section 4 faute d'écart significatif. L'énoncé exige dans le pipeline livré MobileNetV3 en transfert et un GRU fusionnés. Les deux contenus possibles de v1.0 ont été publiés sur des branches séparées et lancés de bout en bout depuis un clone neuf.

Options : (a) paire de la règle, TF-IDF et pixels, poids de v0.5.0 ; (b) paire du plan, GRU et MobileNetV3-Large en transfert ImageNet, entraînés sur les 490 documents du développement (graine 11), seuils réglés sur les prédictions hors pli. Les deux options intègrent la remise à l'endroit de D17.

Critère fixé par le responsable d'axe : le meilleur modèle mesuré, sur les mêmes 15 mesures appariées (5 plis, graines 11, 22, 33).

Résultat : texte, GRU contre TF-IDF, AUC 1,000 pour les deux, différence 0, p = 1,0. Image, transfert ImageNet 0,890 (IC 0,872 à 0,908) contre pixels 0,856 (IC 0,840 à 0,872), différence 0,034, t = 1,89, p = 0,079. Repli image seule au rappel 0,90 : précision hors pli 0,667 (204 vrais positifs, 102 faux positifs) pour le transfert, contre 0,644 (204, 113) pour les pixels. Fusion : poids de l'image 0 dans les deux cas. Démonstration de 10 PDF avec une couverture tournée : 10 labels corrects sur 10 et 17 champs exacts sur 20 dans les deux cas. Temps O5 de v1.0.0 sur les 98 documents de validation : 0,38 s CPU par page (IC 0,29 à 0,48, maximum 1,64 s), contre 0,30 s pour v0.5.0 sans remise à l'endroit ; l'écart vient surtout de la remise à l'endroit des scans (`resultats/recette/mesure_o5_validation_v1.0.0.json`).

Choix : (b), décidé par LINAMOU Guy Aristide, responsable de l'axe 1, le 19 décembre 2026. La paire du plan a la meilleure AUC mesurée en image, égale la paire de la règle en texte et répond au noyau obligatoire de l'énoncé. La règle 4 est amendée pour v1.0 seulement (section 4 de `regles_decision.md`).

Alternative écartée : (a), qui est la plus simple et que les règles 1 et 2 de la section 4 auraient gardée, l'écart en image n'étant pas significatif ; elle ne remplit pas l'exigence de l'énoncé. Elle reste publiée (v0.5.0) et sert de retour arrière.

Limite : l'avantage du transfert n'est pas significatif sur 15 mesures d'un corpus synthétique ; il reste à mesurer sur les vrais mémoires. Les poids publiés font 18 Mo.

## D19 Règles de couverture pour les vrais mémoires (v1.1.0)

Contexte, 21 décembre 2026 : sur la première vraie couverture examinée, v1.0.0 extrait un champ juste sur quatre. Le thème y est annoncé par un libellé, les encadrants sont sur deux colonnes avec leur fonction, et l'OCR coupe l'année académique après la première année.

Options : (a) modifier l'heuristique de v1.0.0 ; (b) écrire une seconde heuristique et une seconde normalisation, choisies par le manifeste de la version.

Critère : ne pas toucher à la version évaluée par le test scellé, et ne pas dégrader le corpus synthétique (comparaison appariée sur les 226 mémoires du développement).

Résultat : champs exacts 0,968 pour v1.0.0 et 0,970 pour les nouvelles règles seules (4 gagnés, 2 perdus, p = 0,69).

Choix : (b). `extraction.regles` vaut `figees` pour v0.5.0 et v1.0.0, `reelles` pour v1.1.0.

Limite : les règles sont écrites d'après une page réelle et les motifs relevés dans le dépôt par l'équipe. Leur effet sur l'ensemble des vrais mémoires reste à mesurer.

## D20 YOLOv8n en arbitre des règles, poids privés

Contexte : le YOLOv8n de TCHAKOENG, appris sur des couvertures vraies et fictives, atteint une mAP@0,5 de 0,969 sur ses 27 pages de validation, mais 0,371 sur les couvertures synthétiques de la chaîne. Celui de TCHATCHOUANG, appris sur du synthétique, tombe à 0,074 sur 32 vraies pages. Aucun des deux ne peut remplacer les règles seul.

Options : (a) YOLO seul ; (b) règles seules ; (c) règles prouvées par le texte d'abord, YOLO pour combler et contredire.

Résultat sur les 226 mémoires synthétiques : (c) 0,976 contre 0,970 pour (b) et 0,968 pour v1.0.0 (9 gagnés, 2 perdus, p = 0,065). Sur 45 couvertures, (a) donne 0,35 de mAP@0,5.

Première version de la règle, corrigée le jour même : YOLO contredisait une année lisible dans le texte et un thème bien placé avec une confiance de 0,26 (8 champs perdus). Depuis, une année lue n'est jamais contredite et une contradiction exige une confiance de 0,5.

Choix : (c), dans une version candidate. Les poids ont appris de vraies pages : ils restent dans le dossier privé, seule leur empreinte est publiée. Sans eux, la version fonctionne avec les règles seules.

## D21 Convention de comparaison des vrais mémoires, référence de recette sur v1.0.0

Contexte : l'évaluation réelle comparait les champs caractère par caractère. Une année annotée « 2023-2024 » était toujours fausse face à « 2024 », et deux encadrants lus dans un autre ordre aussi. La référence de recette visait encore v0.5.0, alors que D18 retient v1.0.0.

Choix : vérité et prédiction passent par la même mise en forme (dernière année, personnes sans titre ni ordre, thème sans libellé) ; l'ancienne mesure reste publiée sous le nom `exactitude_stricte`. La référence de recette est régénérée pour v1.0.0, avec les empreintes de son manifeste. La commande `gerer_registre inscrire-publiee` inscrit une version publiée comme candidate depuis un clone neuf ; la promotion reste nominative.

État : le contrôle du 21 décembre rend NON PRET pour deux raisons qui demandent une personne : l'archive rescellée (D13) n'est pas dans l'environnement de contrôle, et v1.0.0 n'est pas promue.

## D22 Autorisation d'ouverture du test scellé et corrections faites avant l'ouverture

Contexte, 22 décembre 2026 : LINAMOU Guy Aristide, responsable de l'axe 1, a remis une autorisation signée. Elle valide v1.0.0 et autorise une seule ouverture de l'archive d'empreinte `766953742b59c4b78a8e9a5399743b142ead41ea8fec15768d7139129dcfa47f`, fournie chiffrée. Le document signé reste hors du dépôt ; SHA-256 du PDF : `919535e63c419ec1f875a4f9fc0bfe240292f4a99f6808e1c2c624b44dabda59`.

Relecture de `evaluer_test_scelle.py` avant l'ouverture, sans accès à l'archive. Deux défauts auraient gâché l'unique ouverture :

1. `catalogue.csv` du test, livrable demandé, était écrit dans un dossier temporaire puis supprimé ;
2. un seul PDF illisible faisait échouer le calcul des métriques avant la sauvegarde des sorties.

Choix : sorties sauvegardées avant les métriques, catalogue publié, document illisible compté comme non reconnu, intervalles de O2 et de O3 calculés comme le prévoit `plan_evaluation_scellee.md`. Les définitions de O1, O2, O3 et O5, les seuils et les modèles ne changent pas.

Preuve : `repetition_generale.py` rejoue toute la procédure sur 38 mémoires et 44 autres documents du développement, les effectifs du test, plus un PDF tronqué. Les quatre contrôles sont réussis (`resultats/recette/repetition_generale.json`). Aucun score n'est publié pour cette répétition : elle porte sur des documents déjà vus.

Reste à recevoir : l'archive chiffrée et son mot de passe, par un autre canal que le dépôt et la messagerie du projet.

## D23 Première mesure sur de vrais mémoires et version v1.2.0 candidate

Contexte, 22 décembre 2026 : accès aux deux dossiers du Drive. Jusque-là, aucune version complète n'avait été mesurée sur de vrais mémoires.

Options : (a) garder v1.1.0 candidate ; (b) écrire v1.2.0 d'après les erreurs vues sur de vrais documents, avec une moitié de contrôle.

Critère : gain significatif sur la moitié de contrôle (McNemar exact, 5 %), sans dégrader le corpus synthétique.

Résultat, moitié de contrôle de 29 mémoires, code figé avant la mesure : v1.0.0 0,388, v1.1.0 0,621, v1.2.0 0,793 (0,689 à 0,888). Contre v1.1.0 : 20 champs gagnés, aucun perdu, p < 0,001. Sur 226 mémoires synthétiques : 0,977 contre 0,968 pour v1.0.0 (9 champs gagnés, 1 perdu) et 0,976 pour v1.1.0, donc aucune régression.

Choix : (b), v1.2.0 publiée comme **candidate**. v1.0.0 reste la version par défaut et celle du test scellé : la changer maintenant invaliderait la recette autorisée en D22. La promotion demande la relecture humaine des transcriptions et une validation nominative.

Correctif ajouté après la mesure : vérification de la rotation proposée par l'OSD. Il porte le contrôle à 0,853, valeur non indépendante.

Traitement des données : 64 extraits lus dans un espace de travail privé, à la demande de TANKEU SEMA Aurélien. La confirmation écrite attendue en R12 ne vise que Colab ; elle doit aussi couvrir ce traitement. Aucun nom, page ou identifiant n'est publié.

Détail : [evaluation_vrais_memoires.md](evaluation_vrais_memoires.md).

## D24 Colonne `filename` dans catalogue.csv

Contexte, 23 décembre 2026 : une ligne du catalogue ne permettait pas de retrouver le fichier déposé. Un vrai mémoire reçoit un `doc_id` du registre privé, sans rapport avec son nom.

Options : (a) ajouter la colonne en fin de ligne ; (b) l'ajouter juste après `doc_id`.

Choix : (b), demandé par TANKEU SEMA Aurélien. Le backend exporte déjà `filename` à cette place dans son propre `catalogue.csv`. La valeur est le nom du fichier déposé, extension comprise, sans le dossier ; une photo garde son nom d'image. `VERSION_CONTRAT` reste 1.0, car aucune colonne n'est retirée. Un lecteur qui se fie à la position des colonnes doit passer aux noms.

Preuve : 14 PDF synthétiques passés dans v1.0.0 avant et après le changement. Prédictions et extractions sont identiques hors temps de calcul, le catalogue aussi hors nouvelle colonne. Le test scellé reste donc évaluable sur v1.0.0 ; son catalogue aura la colonne.

Limite : le catalogue ne liste que les documents reconnus comme mémoires. Un fichier classé « autre » figure dans `predictions.json`, un fichier illisible dans `erreurs.json`. Un nom de fichier réel peut contenir le nom de l'auteur : le catalogue des vrais mémoires reste privé.

## D25 Un fichier envoyé à v1.2.0 donne une ligne complète du catalogue

Contexte, 23 décembre 2026 : envoyé seul sous son nom d'origine, un mémoire était rejeté par toutes les versions (`IdentifiantHorsContrat`) et `catalogue.csv` sortait vide. Le résumé n'était cherché que dans les dix premières pages, sous un titre seul sur sa ligne.

Choix, pour v1.2.0 seulement, toujours candidate :

1. un fichier sans `MNM-XXXXXX` dans son nom reçoit un identifiant du registre privé, réservé sous verrou pour que deux envois simultanés n'aient pas le même ; un même contenu garde le sien ;
2. le résumé est cherché dans les 25 premières pages, y compris dans un scan ; en-têtes et pieds de page retirés, suite sur la page suivante ajoutée, abstract repris à défaut de résumé français (`resume_reel.py`).

Correctif commun à toutes les versions : une zone qui dépasse le bord de la page y est ramenée. Sur un vrai scan, une zone de v1.0.0 à -0,2 pixel faisait refuser `predictions.json` et perdre tout le lot. Une zone déjà dans la page n'est pas modifiée.

Mesure sur 22 vrais mémoires complets, tirés en deux moitiés avant d'écrire les règles. Résumés trouvés en réglage : 11 sur 11, contre 8. En contrôle, code figé : 11 trouvés sur 11 contre 9, dont 10 corrects ; le onzième était l'abstract d'un fichier sans couverture, dont le résumé est en page 1. Ce cas est corrigé après la mesure.

| 17 mémoires avec couverture, 67 champs présents | v1.0.0 | v1.2.0 |
|---|---|---|
| exacts | 25 | 46 |
| faux | 33 | 14 |
| vides | 9 | 7 |
| valeurs inventées sur les 5 fichiers sans couverture | 7 | 0 |
| résumés trouvés, sur 22 | 17 | 22 |
| CPU par document | 1,3 s | 3,0 s |

La référence de ce tableau a été établie en partie à partir de sorties de v1.2.0 relues par un assistant IA : il favorise v1.2.0. La mesure indépendante reste celle de D23 (0,388 contre 0,793).

Non-régression : 47 extraits de vrais mémoires, quatre champs identiques avant et après ; 226 mémoires synthétiques, 0,968 pour v1.0.0 et 0,977 pour v1.2.0, 212 et 213 résumés exacts, aucun perdu.

Limites : un champ lu dans le texte natif a toujours une confiance de 1, même faux. La file de vérification ne suffit donc pas : toute fiche doit rester « à vérifier » (RG02). La précision de la classification sur de vrais documents « autre » n'est pas mesurée.

## D26 v1.2.0 version principale, v1.0.0 en secours

Contexte, 23 décembre 2026 : le backend a besoin d'une version à appeler. D23 gardait v1.0.0 par défaut en attendant la relecture des transcriptions et la recette scellée.

Options : (a) garder v1.0.0 ; (b) v1.2.0 seule ; (c) v1.2.0 en principal et v1.0.0 en secours.

Choix : (c), décidé par TANKEU SEMA Aurélien ; l'approbation de la pull request par un autre membre vaut validation. Sur les vrais mémoires, v1.2.0 est exacte deux fois plus souvent (0,793 contre 0,388 en contrôle, D23) et laisse vide un champ qu'elle ne trouve pas, là où v1.0.0 prend une dédicace pour un thème. Sur le synthétique, elle ne perd rien (0,977 contre 0,968).

1. `configs/axe1.yaml` sépare trois rôles : `version` (1.2.0), `version_secours` (1.0.0) et `version_recette` (1.0.0, rapport et test scellé).
2. Le secours ne sert qu'en cas d'erreur de v1.2.0 et seulement si aucune version n'est demandée. Le document est cité dans `predictions.json` et envoyé en vérification. Un champ vide n'est jamais rempli par v1.0.0.
3. Un libellé en gras suivi du nom (« Encadreur école : Dr X ») rognait le nom. La zone part maintenant du libellé. Effet sur 69 vrais documents : un champ gagné, aucun perdu ; 226 synthétiques inchangés.

Ce qui ne change pas : v1.0.0, l'évaluation scellée et l'autorisation D22, qui nomment leur version. Si un registre privé déclare une version active, elle l'emporte sur la configuration : le dossier de données du service ne doit pas contenir un registre où v1.0.0 est active.

Réserves : les 60 transcriptions de D23 ne sont pas relues par une personne (R4) ; v1.2.0 n'a pas de résultat sur le test scellé ; YOLOv8n reste facultatif, ses poids sont privés et sous AGPL-3.0.

## D27 Service en mémoire pour le backend

Contexte, 24 décembre 2026 : le backend crée une fiche vide à chaque import et attend l'axe 1 (`pending_axis_1`). Le pipeline écrivait cinq fichiers, rechargeait ses modèles à chaque appel, imposait ses identifiants et tenait un registre et une file nominative sur disque.

Options : (a) laisser le backend relire `extraction.json` et `catalogue.csv` ; (b) un service HTTP séparé ; (c) un paquet Python appelé par le worker Celery.

Choix : (c), demandé par TANKEU SEMA Aurélien. Le worker, la file et les reprises existent déjà ; un service HTTP ajouterait un hébergement, un secret partagé et ses propres pannes. En cas d'écart entre le cahier des charges et le code de l'axe 2, le code fait foi : le résultat porte les noms de `JobStatus`, d'`ExtractionResult` et de `create_memory`.

1. Le paquet `mnemia_axe1` appelle le même cœur que la ligne de commande (`traiter_document`), qui rend maintenant ses motifs de vérification au lieu de seulement les écrire.
2. La confiance affichée est une régression logistique sur le champ, le support, la lecture, la présence d'un libellé et les anomalies de la valeur. Mesure sur 34 vrais mémoires, 133 champs, un document laissé de côté à la fois : 39 % des erreurs signalées contre 11 % avec la confiance de lecture, 1,7 % de champs exacts signalés à tort contre 0,9 %.
3. Les photos suivent les paragraphes 4.4 et 4.5 du cahier, avec deux écarts. Le seuil de reflet proposé refusait 6 scans réels lisibles sur 15 : il ne donne plus qu'un avertissement. Une page claire n'est plus un défaut.

Preuve de non-régression : 129 documents, dont 69 vrais, passés dans v1.2.0 et v1.0.0 avant et après. Prédictions, extractions, catalogues et files de vérification sont identiques hors temps de calcul.

Le backend n'est pas modifié ici : un patch testé lui est proposé ([integration_backend.md](integration_backend.md)).

Réserves : l'effectif de calibration est faible et sa vérité n'est pas relue par une personne ; le redressement des photos n'a pas d'effet démontré (75 champs exacts sur 80 contre 72, photos simulées) ; les images Docker n'ont pas été construites. Porter les deux modèles vers ONNX, déjà présent dans le backend, supprimerait PyTorch et environ la moitié de la mémoire : à étudier si l'hébergement l'exige.
