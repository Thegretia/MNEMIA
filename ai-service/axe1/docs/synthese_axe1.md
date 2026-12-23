# Axe 1 : travail réalisé du 16 au 24 décembre 2026

Synthèse pour les autres axes. Chaque ligne renvoie au document ou au fichier qui la prouve. Pour brancher le pipeline : [integration_backend.md](integration_backend.md).

Responsable de l'axe : TANKEU SEMA Aurélien Parfait.

## 1 Ce que fait le pipeline

| Étape | Traitement | Code |
|---|---|---|
| 1. Entrée | PDF, JPG ou PNG, reconnu à ses premiers octets ; photo redressée et contrôlée | `mnemia_axe1/service.py`, `commun/photo.py` |
| 2. Support | texte natif ou scan ; page ramenée à l'A4 et remise à l'endroit | `commun/orientation.py`, `sous_axe_1_1_corpus/scan.py` |
| 3. Classification | mémoire ou autre : GRU sur le texte, MobileNetV3 sur l'image quand le texte manque | `sous_axe_1_2_classification/` |
| 4. Détection | quatre zones de la page de garde : thème, auteurs, encadrants, année | `sous_axe_1_3_detection/` |
| 5. Extraction | texte natif ou Tesseract, colonne par colonne ; résumé cherché dans les 25 premières pages | `sous_axe_1_4_extraction/` |
| 6. Résultat | fiche typée, confiance par champ, motifs de revue, filière | `mnemia_axe1/` |

Deux entrées pour un même cœur : la ligne de commande écrit `catalogue.csv` et les fichiers JSON du contrat ; le service rend le résultat en mémoire au backend.

## 2 Versions

| Version | Date | Contenu | Rôle |
|---|---|---|---|
| v0.5.0 | 16 et 17 décembre | première chaîne complète, modèles simples | historique |
| v1.0.0 | 19 décembre | MobileNetV3 préentraîné et GRU, règles de mise en page | secours, et version du test scellé |
| v1.1.0 | 21 décembre | règles écrites pour les vraies couvertures | remplacée |
| v1.2.0 | 22 et 23 décembre | lecture par colonnes, dédicace écartée, résumé des vrais mémoires, fichier au nom quelconque | **principale** |

## 3 Mesures

| Mesure | v1.0.0 | v1.1.0 | v1.2.0 | Source |
|---|---|---|---|---|
| Champs exacts, 29 vrais mémoires de contrôle | 0,388 | 0,621 | **0,793** (0,689 à 0,888) | [evaluation_vrais_memoires.md](evaluation_vrais_memoires.md) |
| Champs exacts, 226 mémoires synthétiques | 0,968 | 0,976 | 0,977 | D23 |
| Résumés trouvés, 22 mémoires complets | 17 | non mesuré | 22 | D25 |

Le corpus synthétique donnait des scores presque parfaits et ne disait rien des vraies couvertures. Il ne sert plus qu'à vérifier qu'une correction ne casse rien.

## 4 Travaux par sous-axe

| Sous-axe | Livré |
|---|---|
| 1.1 Corpus | 572 documents synthétiques, dont 82 scellés ; identifiant unique `MNM-XXXXXX` ; doublons, découpage, contrôle anti-fuite ; référentiel et inventaire des vrais mémoires, hors dépôt |
| 1.2 Classification | GRU, MobileNetV3 en transfert ImageNet, TF-IDF, fusion et seuils ; lecture d'une seule modalité quand l'autre manque |
| 1.3 Détection | règles de mise en page, YOLOv8n synthétique (mAP 0,074 sur 32 vraies pages) puis entraîné sur des pages vraies et fictives (0,969 sur 27 pages, poids privés et facultatifs) |
| 1.4 Extraction | Tesseract retenu contre EasyOCR, prétraitement des scans, normalisation des noms et des années, export du catalogue |
| Intégration | pipeline, publication et contrôle des poids par SHA-256, boucle de correction humaine, préparation du test scellé, 832 tests |

Le détail par tâche et par auteur est dans [recensement_taches.md](recensement_taches.md) ; les choix et leurs raisons, de D1 à D27, dans [journal_decisions.md](journal_decisions.md).

## 5 Ce que le 24 décembre ajoute (D27)

| Réforme | Avant | Maintenant |
|---|---|---|
| 1. Résultat en mémoire | cinq fichiers à relire | `process()` rend un dictionnaire |
| 2. Modèles | rechargés à chaque appel | chargés une fois par processus |
| 3. Identifiant | `MNM-XXXXXX` et registre sur disque | celui du backend, aucun registre |
| 4. Statuts | à déduire de trois fichiers | ceux de `JobStatus`, avec un code d'erreur |
| 5. Types | texte vide, année en texte | `None`, année entière, limites du backend |
| 6. Noms sur disque | file de vérification nominative | motifs dans le résultat, rien sur disque |
| 7. Installation | dépôt entier et outils de corpus | paquet `mnemia-axe1`, 13 dépendances, Python 3.12 |
| 8. Confiance | toujours 1 sur un texte natif | probabilité estimée, calibrée sur de vrais mémoires |
| 9. Texte par personne | un bloc pour tous | la ligne lue pour chaque nom |
| 10. Photos | lues sans contrôle | redressées ; refus motivé si elles sont illisibles |
| 11. Chatbot et recherche | non fournis | `read_pages` et `read_cover` |
| 12. Filière | non lue | choisie dans la liste du backend |
| 13. Délai | aucun | 120 secondes, y compris pendant l'OCR |

La ligne de commande, les poids et les règles de lecture ne changent pas : 129 documents donnent des sorties identiques avant et après.

## 6 Limites connues

- Le test scellé n'est pas ouvert. v1.0.0 est la version visée par l'autorisation (D22).
- Les transcriptions des 60 vrais mémoires, saisies par un assistant IA, n'ont pas été relues par une personne : 0,793 est provisoire.
- La précision de la classification sur de vrais documents « autre » n'est pas mesurée.
- Environ un champ de couverture sur cinq est faux ou vide avec v1.2.0, et la confiance ne signale que 39 % des erreurs : la vérification humaine reste nécessaire.
- Les seuils de qualité des photos n'ont été essayés que sur des images simulées et des scans.

L'assistant Claude a servi à écrire la première chaîne, les reprises, v1.1.0, v1.2.0 et le service du 24 décembre.
