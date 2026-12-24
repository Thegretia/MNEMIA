# Compte rendu Jour 2 : registre des lots et échantillon contrôlé (lot60b)

> Note du 18/12/2026 : les identifiants cités ici (`SYN-MEM-…`, `DOC-…`, `_SCAN`) sont ceux de l'époque. Ils ont été
> remplacés par ceux de la chaîne (`MNM-XXXXXX`) ; la correspondance est dans
> `resultats/1_1_corpus/correspondance_anciens_identifiants.csv` (lot60b : `SYN-MEM-0007` -> `MNM-202007`,
> `SYN-MEM-0007_SCAN` -> `MNM-702007`).

Sous-axe 1.1, 17/12/2026, données : lot60b, 100 % synthétique (niveau N0). Registre nominatif : en pièce jointe du ticket JIRA.

## 1. Décision de règle (17/12)
Une seule règle pour tous : **au plus une boîte par classe et par page**, y compris `encadrants` (une boîte englobant académiques et professionnels, sous les titres de bloc). Guide mis à jour en v1.1. Seuil d'accord unique : IoU ≥ 0,80. À confirmer par TCHAKOENG dans JIRA ; labels de référence du lot60b déjà conformes.

## 2. Registre d'assignation (fait)
- 60 pages, 4 lots de 15, graine 42, reproductible (`repartir_lots.py --lot-double LOT01 --controleur ...`).
- Contrôleur : tout LOT01 (15 pages) + 4 pages tirées dans LOT03/LOT04 : 19 pages en double annotation.
- LOT01 mélange les deux styles de couverture (6 « enspd », 9 « classique »).
- Identifiant officiel : `document_id` = « DOC- » + 16 premiers caractères du SHA-256 du PDF (manifeste du lot60b et `pages_index.csv` de MENEHENOUE : 60 lignes, 0 anomalie, 60 identifiants uniques, 60 pages en portrait 1240×1754). L'ancien identifiant SYN-MEM-NNNN reste dans la colonne `id_synthetique` du registre.
- Les labels de référence sont renommés vers les identifiants DOC par `scripts/renommer_vers_doc_id.py` (60 renommés, 0 sans correspondance, 0 erreur au contrôle de format).

## 3. Contrôles faits sur les labels de référence générés (mesurés)
| Contrôle | Résultat |
|---|---|
| `check_yolo_export.py` sur 60 labels, noms alignés | 0 erreur, 0 avertissement, 4 zones sur chaque page |
| Même contrôle sans alignement des noms | 120 erreurs, toutes de nommage |
| Cohérence labels / `fields` / `annotations_scans.json` | IoU 1,000 sur 240 boîtes (cohérence interne du générateur) |
| Ordre vertical theme < auteurs < encadrants < annee | respecté sur 60 pages |
| Vérification visuelle sur planches | boîtes sur les bonnes zones ; précision des bords à contrôler en plein format sur ~10 pages |

## 4. Échantillon contrôlé : à compléter après la double annotation de LOT01
| Mesure | Valeur |
|---|---|
| Pages doublement annotées (LOT01) | 15 |
| Erreurs du script de contrôle sur l'export du contrôleur | __ |
| Accord global entre annotateur et contrôleur (IoU ≥ 0,80) | __ % |
| Classe la plus en désaccord | __ |
| Accord de chaque annotateur avec la référence générée | __ % |
| Temps moyen par page | __ min |

## 5. Anomalies remontées
`message_anomalies_1.3.md` (A1 à A7, dont les splits de DASSI et le statut « pilote » du lot60b). Corrections de scripts : `lots.py` (split vide, illisibles, doublons) et `controle.py` (fichier invalide).

## 6. Limites
- Lot synthétique : valide le circuit, pas la variété des vraies couvertures.
- Labels générés = référence automatique, pas une annotation humaine.
- Aucun split attribué à ces 60 pages (colonne `split` du manifeste vide ; le script de DASSI exige les classes mémoire et autre, or le lot60b n'a que des mémoires). Proposition en attente de décision : lot60b traité comme lot pilote, jamais dans le test scellé ; seul LOT01 part chez 1.3 d'ici là.
