# Rapport de préparation OCR - Sous-axe 1.1, jour 1 (16/12/2026)
Auteure : MATOUKAM CHOMSEM Mary · Lot examiné : **lot60b** (60 scans synthétiques N0, 150 dpi, 1240×1754)

> **Périmètre et limite.** Ce rapport repose sur les fichiers de métadonnées (manifeste, annotations, rapports de vérification et de qualité). Les PDF/JPG des scans n'étaient pas disponibles : **aucun OCR n'a encore été lancé**. Les verdicts d'exploitabilité sont donc des *prévisions* issues des paramètres de dégradation, à confirmer par l'exécution de `verif_scans_ocr.py` sur les images.

## 1. Cohérence du lot
| Contrôle | Résultat |
|---|---|
| Scans dans le manifeste / annotations / vérification | 60 / 60 / 60, identifiants concordants |
| Scans refusés | 0 |
| Type de PDF | 60 `scan_simule` (PDF image, sans couche texte), 1 page chacun |
| Dimensions | 1240×1754 px partout (A4 à 150 dpi) |
| Quatre zones par page | 60/60 pages avec `titre`, `auteurs`, `encadrants`, `annee` |
| Boîtes hors de l'image | 0 |
| Boîtes de hauteur < 40 px | 0 (minimum : annee 55 px, auteurs 43 px) |
| Données | 100 % synthétiques (N0), `synthetique: true` |

## 2. Exploitabilité OCR prévue
Répartition des dégradations : léger 27, moyen 23, fort 10. Moyennes par niveau :

| Niveau | Flou | Bruit σ | JPEG | Rotation | Pliures | Perforations |
|---|---|---|---|---|---|---|
| Léger (27) | 0,32 | 2,7 | 83 | 0,33° | 0 | 3 |
| Moyen (23) | 0,57 | 5,3 | 72 | 0,70° | 8 | 3 |
| Fort (10) | 1,10 | 8,6 | 58 | 1,04° | 6 | 4 |

Score de risque (flou ≥ 0,8, bruit ≥ 7, JPEG ≤ 45, rotation ≥ 1,5°, pliure, contraste < 0,8) :
- **36 scans sans facteur critique**, 14 avec un facteur : OCR attendu correct.
- **10 scans à risque (≥ 2 facteurs)** : lecture probablement dégradée, à tester en priorité :
  `SYN-MEM-0033`, `0029` (4 facteurs) ; `0045`, `0043`, `0027`, `0013`, `0012` (3) ; `0050`, `0048`, `0008` (2).
- Globalement : rotation maximale 1,97°, flou max 1,58, bruit max 11,99, JPEG de 49 à 92 : le lot reste lisible avec prétraitement.

## 3. Points d'attention pour l'OCR
1. **Résolution de 150 dpi** (le contrat prévoit 200 dpi). Tesseract donne de meilleurs résultats vers 300 dpi : agrandir x2 (interpolation bicubique) avant lecture, surtout pour `annee` (55-77 px de haut) et `auteurs` (43 px minimum).
2. **Libellés dans les boîtes** : 36 boîtes `annee` contiennent « Année académique » et 26 boîtes `titre` contiennent « THÈME : » (style enspd). Le guide demande les valeurs seules : prévoir un nettoyage de ces préfixes après OCR, sinon le taux de champs exacts (O3) sera pénalisé.
3. **Années au format « 2024/2025 »** (12 cas) : normaliser vers 2025 comme prévu dans `valeurs`.
4. **Pas de couche texte** (scans simulés) : l'OCR est obligatoire, pas d'extraction native de repli.
5. **Identifiants** : 26 `doc_id` de lot60b sont identiques à lot60 pour un contenu différent. Les scans portent `source_sha256` pour lever l'ambiguïté ; demander un versionnement (ex. `SYN-MEM-v2-0001`).
6. **Classe « autre » absente** : les 60 scans sont des pages de garde « mémoire ». La vérification « classés correctement » ne peut porter que sur cette classe tant qu'aucun scan « autre » n'est fourni.

## 4. Prétraitement recommandé (ordre)
1. Agrandir x2 (150 → 300 dpi), conversion en niveaux de gris.
2. Débruitage (non-local means léger) ; flou ≥ 0,8 : accentuation modérée.
3. Redressement si |rotation| > 1° (les angles et décalages sont connus dans le manifeste).
4. Binarisation adaptative (gaussienne) ; test de comparaison avec/sans, comme fait par `verif_scans_ocr.py`.
5. Lecture par zone (crops issus des boîtes) avec Tesseract `fra+eng`, `--psm 6` pour titre/encadrants, `--psm 7` pour année.

## 5. Suite
- Exécuter `verif_scans_ocr.py` sur les images dès réception du dossier `pages/` ou `pdf/` et compléter ce rapport (confiance OCR réelle, liste confirmée des pages inexploitables).
- Transmettre aux équipes 1.1 les points 2, 3, 5 et 6 ci-dessus.
