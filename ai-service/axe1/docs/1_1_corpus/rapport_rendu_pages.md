# Rapport de rendu des pages 

> Note du 18/12/2026 : les identifiants cités ici (`SYN-MEM-…`, `DOC-…`, `_SCAN`) sont ceux de l'époque. Ils ont été
> remplacés par ceux de la chaîne (`MNM-XXXXXX`) ; la correspondance est dans
> `resultats/1_1_corpus/correspondance_anciens_identifiants.csv` (lot60b : `SYN-MEM-0007` -> `MNM-202007`,
> `SYN-MEM-0007_SCAN` -> `MNM-702007`).


**Projet MNEMIA, Axe 1 Données & IA, Sous-axe 1.1 (Corpus, collecte & annotations)**
Auteure : MENEHENOUE Cyrielle Gladys
Tâche : rendre les PDF synthétiques en images de pages et contrôler dimensions/orientation, avec images rattachées aux `document_id`.

## 1. Résultat en bref
- **60 PDF synthétiques (lot60b de Djontu) rendus en 60 images PNG**, toutes en portrait, **1240 × 1754 px (A4, 150 dpi)**.
- **0 alerte** sur les 60 pages : dimensions, orientation et rattachement au `document_id` conformes.
- Chaque image est rattachée au **`document_id` du format d'Aelle** (`DOC-` + 16 premiers caractères du SHA-256 du PDF) et nommée `<document_id>_p1.png` ; `pages_index.csv` relie image, `document_id`, ancien identifiant `SYN-MEM-…`, dimensions, orientation et alertes.
- Les 60 `document_id` sont tous présents dans le manifeste régénéré avec le script d'Aelle (complété : `source_kind` = synthetic, `document_type` = memoire) ; ce manifeste passe son vérificateur sans erreur ; aucun doublon.
- **4 tests automatiques réussis.**

## 2. Ce qui a été fait
### 2.1 Travail préparatoire sur des PDF réels 
- Inventaire du dossier Drive partagé : 29 PDF, 8 images, 2 archives ZIP ; 26 mémoires distincts probables (doublons repérés par titre).
- Sélection de 10 PDF pilotes (4 numériques, 6 scannés) et copie dans un dossier privé.
- Script de rendu de la page de garde avec contrôle qualité (netteté, luminosité, contraste). Résultat : 4 PDF à texte exploitable, 6 PDF sans couche texte (OCR nécessaire pour confirmer la page de garde).
- Limite : l'alerte « flou » sur 4 scans n'est pas confirmée ; elle vient probablement de l'agrandissement à 300 dpi. Contrôle visuel à faire.

### 2.2 Livrable du jour : rendu des pages synthétiques
- Script `scripts/rendu_pages.py` (PyMuPDF) : rend toutes les pages, calcule le `document_id` au format d'Aelle, garde l'identifiant d'origine (`SYN-MEM-…`) dans la colonne `id_synthetique`, puis vérifie le `document_id` dans le manifeste, les dimensions attendues, le format paysage et la rotation du PDF.
- Contrôle d'orientation : comparaison de la page rendue à l'image source de Nerge, avec une marge de décision.
- Un premier réglage donnait 4 faux positifs (« tournée à 180° ») ; après contrôle visuel, les 4 pages étaient à l'endroit. Le critère a été durci (marge de 0,25).
- Validation sur cas fabriqués : une page retournée de 180°, une page paysage et un `document_id` inconnu sont bien détectés.
- Un fichier illisible est isolé (`ERREUR`) sans arrêter le lot.

## 3. Vérification des travaux des autres membres
| Livrable | Auteur | Contrôle effectué | Résultat |
|---|---|---|---|
| Couvertures synthétiques (60 PNG, labels YOLO, champs) | Nerge | `--check` du générateur et pytest | Contrôle OK ; 11 tests réussis |
| Scans synthétiques (60 PDF, manifeste, rapport) | Djontu | Empreintes SHA-256 des 60 PDF et des 60 JPG ; dimensions ; textes des champs comparés à ceux de Nerge | 0 erreur ; 60/60 identiques ; 1240 × 1754 partout |
| Manifeste et vérificateur | Aelle (pour Halimatou) | Vérificateur lancé sur ses données de test, puis manifeste régénéré avec son script sur les 60 scans et complété avec `fusionner_colonnes.py` | 0 erreur sur 4 fichiers de test, puis 0 erreur sur 60 lignes |

## 4. Points d'attention à remonter
1. **Aucune classe « autre »** dans les corpus synthétiques actuels (rappel de Nerge) : le classifieur ne pourra pas encore être évalué sur la classe négative.

## 5. Livrables et preuves
- `scripts/rendupages.py`, `tests/test_rendu_pages.py`, `pages_index.csv`, `data/manifest_scans60_synthetiques.csv`, `requirements.txt` et `docs/README_rendu_pages.md` (code et index, à pousser sur la branche `cyrielle-rendu-couverture`).
- Images (142 Mo, synthétiques niveau N0) : conservées sur Drive privé, non poussées sur GitHub.
- Commande de reproduction : `python scripts/rendu_pages.py --src <pdf> --out <images> --manifest <manifest.csv> --ref <images_sources>`.

## 6. Prochaines étapes
- Appliquer le rendu aux autres lots dès leur arrivée et aux scans plus dégradés, avec une détection d'orientation par OCR si nécessaire.

*Outils : PyMuPDF, pytest. Revue et scripts réalisés avec l'aide d'un assistant IA (Claude), vérifiés par exécution.*
