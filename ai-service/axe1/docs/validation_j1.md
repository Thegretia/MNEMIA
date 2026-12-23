# Validation des tâches du jour 1 (16/12/2026)

> Note du 18/12/2026 : les identifiants cités ici (`SYN-MEM-…`, `DOC-…`, `_SCAN`) sont ceux de l'époque. Ils ont été
> remplacés par ceux de la chaîne (`MNM-XXXXXX`) ; la correspondance est dans
> `resultats/1_1_corpus/correspondance_anciens_identifiants.csv` (lot60b : `SYN-MEM-0007` -> `MNM-202007`,
> `SYN-MEM-0007_SCAN` -> `MNM-702007`).


État au 18/12/2026, après la reprise des tâches J1 et l'intégration des branches en attente. Pour chaque tâche du plan de l'axe 1 : le livrable attendu, ce qui le prouve dans le dépôt, la mesure qui le valide, et ce qui reste éventuellement hors du dépôt.

Critère retenu : une tâche est **validée** quand son livrable est dans `ai-service/axe1/`, qu'un test automatique ou une mesure reproductible confirme ce qu'il annonce, et que la suite complète (`ruff check`, `ruff format --check`, `mypy`, `pytest`) passe.

Contrôle global sur `axe1/integration` après fusion : voir la dernière ligne du tableau « Mesures ».

| # | Personne | Tâche J1 | Livrable | Preuve (tests, mesure) | Statut |
|---|---|---|---|---|---|
| 1 | HALIMATOU Sadiya | Manifeste, doc_id, règles de nommage, inventaire | Inventaire complet de tous les formats, `DOC-<sha256[:16]>`, conventions d'identifiants | `tests/test_manifeste.py` (8) ; échantillon du Drive : 19 fichiers sur 19, même manifeste sur deux passages | Validée |
| 2 | MENEHENOUE Cyrielle | Rendre les PDF en images, contrôler dimensions et orientation | `generateurs/rendu_pages.py`, `generateurs/rendu_couvertures.py` (converti en module le 18/12) | `tests/test_rendu_pages.py` (4), `tests/test_rendu_couvertures.py` (2) ; 60 PDF du lot60b rendus, 0 alerte | Validée |
| 3 | KWARISSA LADA Lydia | Numérique ou scanné, doublons, lisibilité | `manifeste/typologie.py`, tableaux de typologie et d'anomalies | `tests/test_typologie.py` (4) ; échantillon du Drive : 19 sur 19 typés, 4 paires de copies | Validée |
| 4 | TSAGUE TIP Nydhelle | Labels mémoire/autre, provenance synthétique | Dictionnaire des classes v1.0 (points « à confirmer » tranchés), `enrichir_manifeste.py`, `preparer_apport_labels.py` | `tests/test_etiquettes.py` (2) ; audit des labels du corpus : deux classes présentes, 0 erreur | Validée (relecture en réunion à cocher) |
| 5 | DASSI Riostelle | Splits, anti-fuite, test scellé | Synthétique : `decoupage.py` ; vrais mémoires : `decoupage_reel.py` | `tests/test_decoupage_reel.py` (7), `tests/test_corpus.py` ; régénération du corpus : même sélection scellée (voir plus bas) | Validée |
| 6 | KONO TCHOUMBA Jordan | Guide THEME/AUTEURS/ENCADRANTS/ANNEE, organisation de l'annotation | Guide 1.1, `annotation/lots.py`, `annotation/controle.py` | `tests/test_kit_annotation.py` (4) | Validée pour l'outillage ; double annotation de LOT01 à terminer (travail humain) |
| 7 | NOUMEDEM MEGNIKENG Nerge | Couvertures synthétiques normalisées | `generateurs/couvertures_synthetiques.py`, 6 exemples | `tests/test_couvertures_synthetiques.py` (11) | Validée |
| 8 | KPOUMIE Amza | Schéma des transcriptions, textes liés aux doc_id | Contrat `transcriptions`, `transcriptions.py` | `tests/test_transcriptions.py` (5) ; 50 transcriptions, 0 erreur | Validée |
| 9 | EVENGUE Philomène | Cohérence des labels, présence des classes, équilibre | `controles/verifier_labels.py` lisant le corpus au format des contrats | `tests/test_verifier_labels.py` (6) ; corpus régénéré : VALIDE, 0 erreur (`resultats/1_1_corpus/coherence_labels_20261218.json`) | Validée |
| 10 | NGETCHOU Ivana | Contrôle des fichiers, chemins, formats, empreintes | `controles/valider_corpus.py`, journal du 17/12 | `tests/test_valider_corpus.py` (25) ; lot60b : VALIDE, 0 erreur ; chemin local nominatif retiré du journal | Validée |
| 11 | TCHAKOENG DANDE Sosthène | Quatre classes de zones, règles des boîtes | Protocole 1.1, `format_yolo/regles_boites.py` | `tests/test_regles_boites.py` (11) ; 5 fichiers de classes concordants | Validée |
| 12 | TCHATCHOUANG Aelle | Format YOLO, lot témoin | Lot témoin de 5 pages, `verifier_lot_temoin.py` | `tests/test_verifier_lot_temoin.py` (1) : 19 annotations, 0 erreur | Validée |
| 13 | DJONTU MOAFO Géraud-René | Scans simulés rattachés aux doc_id | `generateurs/scans_synthetiques/` | `tests/test_scans_synthetiques.py` (7) ; 60 scans du lot60b rattachés | Validée |
| 14 | FOUODJI TAKO Prudencia | Texte natif sélectionnable, existence des champs | `sous_axe_1_4_extraction/analyse_texte_natif.py`, rapport | `tests/test_analyse_texte_natif.py` (3) | Validée ; seuls des agrégats de son analyse des vrais mémoires sont dans le dépôt (protocole des données réelles) |
| 15 | LINAMOU Guy Aristide | Lisibilité des scans, prétraitement minimal | `lot_lisible.py`, `lot_scanne_lisible.csv`, `parametres_pretraitement.yaml` | `tests/test_lot_lisible.py` (5) ; CER mesuré sur toutes les pages scannées (voir plus bas) | Validée |
| 16 | MATOUKAM CHOMSEM Mary | Pages scannées exploitables par l'OCR et classées correctement | `controles/verifier_scans_ocr.py`, rapport du jour 1 | `tests/test_verifier_scans_ocr.py` (5) ; 203 scans du développement : 202 exploitables, labels cohérents après correction de la règle (voir plus bas) | Validée |
| 17 | BEBEY DOUALA Loic | Arborescence du corpus, documents.json | `manifeste/construire_documents_json.py` (identifiant `document_id`), `manifeste.md` | `tests/test_construire_documents_json.py` (6) | Validée |

## Mesures du 18/12

### Régénération du corpus synthétique (DASSI, LINAMOU)
Sur l'ordinateur du responsable d'axe (8 processeurs), `construire_corpus`, `analyse_doublons`, `doublons --seuil 0.0482` puis `decoupage` : 7 min 58 s.

| Contrôle (`resultats/1_1_corpus/bilan_decoupage.json`) | Publié le 16/12 | Régénéré le 18/12 |
|---|---|---|
| Documents, groupes de doublons | 572, 560 | 572, 560 |
| Test scellé, par strate (autre/mémoire × numérique/scan) | 82 (26, 18, 22, 16) | identique |
| Développement, par strate | 490 (153, 111, 134, 92) | identique |
| Cinq plis de validation croisée, découpage temporel (331 / 159) | sans objet | identiques |
| Taille de l'archive scellée | 220 200 960 octets | 220 200 960 octets |
| SHA-256 de l'archive | `055aa314…62e9` | `7c6db393…6a5c` |
| `analyse_doublons.json` | sans objet | identique (un `0.0` devenu `-0.0`) |

Tout est identique, sauf l'empreinte. Cause trouvée : Pillow écrit l'heure de génération dans chaque PDF scanné. Les dates sont figées depuis le 18/12 (`scan.py`, test `test_pdf_scan_identique_a_chaque_generation`). L'empreinte publiée reste celle de l'archive scellée d'origine, gardée hors du dépôt ; elle se vérifie sur cette archive, pas par régénération. Les fichiers de résultats publiés n'ont pas été remplacés.

### Cohérence des labels (EVENGUE, TSAGUE)
Audit sur les 490 documents du développement régénéré : VALIDE, 0 erreur ; `autre` 264, `memoire` 226 ; quatre zones sur chacun des 226 mémoires ; aucune fuite entre entraînement (392) et validation (98). Les 264 avertissements sont tous « document autre sans zone », comportement attendu. Détail : `docs/1_1_corpus/verification_labels.md` §7.

### Lisibilité des pages scannées (LINAMOU, MATOUKAM)
CER de Tesseract mesuré sur les 831 pages scannées du développement (698 de plus qu'avant) : 813 exploitables (97,8 %), 18 non exploitables, 0 non évaluée ; CER moyen 0,7 % avec le prétraitement « fond », 12,5 % sans. Détail : `docs/1_1_corpus/lot_scanne_lisible.md` §4.

### Contrôle OCR des scans (MATOUKAM)
Exécution sur les 203 scans du développement (`resultats/1_1_corpus/controle_ocr_scans_20261218.csv`) : 202 exploitables, 1 non (MNM-000400 : la segmentation automatique de Tesseract ne lit rien, alors que `--psm 6` lit la page sans erreur) ; confiance médiane 94 %. 11 documents « autre » signalés à tort parce que leur couverture porte « Directeur de mémoire » : la règle du contrôle est corrigée et vérifiée sur les 490 couvertures de vérité. Détail : `docs/1_4_extraction/rapport_preparation_ocr_jour1.md` §6.

L'empreinte publiée a été remplacée le 19 décembre par celle de l'archive régénérée sur Colab (D13 du journal).
