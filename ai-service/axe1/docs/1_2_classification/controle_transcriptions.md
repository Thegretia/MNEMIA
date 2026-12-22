# Contrôle qualité des transcriptions d'entrée de la branche texte

Tâche J2 (17/12/2026) de KONO TCHOUMBA Jordan, reprise le 18/12/2026. Outil : `sous_axe_1_2_classification/controle_transcriptions.py`, tests : `tests/test_controle_transcriptions.py` (6).

Résultats :

- `resultats/1_2_classification/controle_transcriptions.csv` : les 490 documents du développement ;
- `controle_transcriptions.json` : la synthèse ;
- `echantillon_transcriptions.csv` : 48 documents tirés pour relecture humaine, avec les colonnes `relu_par` et `accord` à remplir.

## Méthode

Pour chaque document, l'outil compare le texte que voit le GRU (couche texte pour les PDF numériques, OCR Tesseract pour les scans, deux premières pages) à la vérité du générateur sur les mêmes pages, après le même nettoyage (`normaliser_texte`).

| Mesure | Rôle |
|---|---|
| Part des mots de la vérité retrouvés | critère principal (≥ 95 %) |
| Mots discriminants perdus (mémoire, encadreur, soutenu, année...) | aucun toléré |
| Texte vide ; longueur < 80 % de la vérité | non conforme |
| CER et WER | informatifs : un CER > 5 % avec tous les mots retrouvés signale un ordre de lecture différent |

L'échantillon compte 12 documents par strate (numérique ou scan, croisé avec mémoire ou autre), tirés avec la graine 20261217.

## Résultat du 18/12 (corpus régénéré)

| | Documents | Conformes | CER moyen | CER médian | 90e centile | Mots retrouvés |
|---|---|---|---|---|---|---|
| Numériques | 287 | 287 | 0,9 % | 0,0 % | 3,4 % | 100 % |
| Scans | 203 | 202 | 1,7 % | 0,1 % | 5,4 % | 99,6 % |
| **Total** | **490** | **489** | 1,3 % | 0,0 % | 4,3 % | 99,8 % |

- **39 documents** (17 numériques, 22 scans) ont un CER > 5 % alors que tous leurs mots sont présents. Ce sont des couvertures à deux blocs côte à côte, comme « Sous la direction de » à droite : `pdfplumber` ou Tesseract les lisent dans un autre ordre que la vérité. Le contenu est intact. L'ordre des mots change un peu la séquence vue par le GRU, ce qui n'a pas d'effet mesurable ici (AUC 1,0).
- **1 document non conforme : MNM-000400** (scan, « autre », pli 4). Le texte d'entrée ne contient pas la page 1 : seuls 71 % des mots sont retrouvés, et « université », « licence », « mémoire » et « année » sont perdus. La page est pourtant lisible : CER 0,0 sur la même page avec le protocole de mesure (`cer_scans_developpement.csv`, Tesseract `--psm 6` au dpi OCR). La différence vient de `donnees.texte_document`, qui lit la page rendue à 150 dpi avec `--psm 3` (segmentation automatique) : sur cette couverture, la segmentation ne trouve aucun bloc. C'est un cas sur 203 scans, sans erreur de classement ici (document « autre »). Mais un mémoire dans le même cas perdrait ses mots discriminants. Correction proposée pour J3 : lire la couverture en `--psm 6` au dpi OCR, comme la mesure de CER, ou relire en `--psm 6` quand la page 1 est vide.

## Relecture humaine

`echantillon_transcriptions.csv` donne pour chaque document les mesures, le verdict de l'outil et les 160 premiers caractères du texte d'entrée. La relectrice ou le relecteur compare avec le PDF, puis remplit `relu_par` et `accord` (oui ou non). Le taux d'accord avec l'outil sera ajouté à ce document.
