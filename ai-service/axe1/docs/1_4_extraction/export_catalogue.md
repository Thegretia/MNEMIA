# Assemblage de `extraction.json` et export de `catalogue.csv`

Tâche : « Assembler `extraction.json` et produire `catalogue.csv` UTF-8, une ligne par `doc_id` ». Livrables : un pipeline d'export et le `catalogue.csv`.

## 1. Fichiers

| Fichier | Rôle |
|---|---|
| `sous_axe_1_4_extraction/export_catalogue.py` | pipeline : sous-commandes `assembler`, `valider`, `catalogue`, `exporter` |
| `tests/test_export_catalogue.py` | tests pytest (49) |
| `tests/fixtures/extraction/extraction_valide.json` | fixture : 1 document réel (extrait de `extraction_validation.json`) + 2 documents fictifs |
| `tests/fixtures/extraction/documents_exemple.json` | `documents.json` fictif de 4 documents, conforme à `documents.schema.json` |
| `tests/fixtures/extraction/catalogue_exemple.csv` | catalogue produit à partir de ces deux fixtures (test « octet pour octet ») |
| `contrats/extraction.schema.json`, `contrats/catalogue.contrat.json` | contrats du dépôt ; colonne `filename` ajoutée au second par D24 |

Dépendance : `jsonschema`.

## 2. Ce que fixe le contrat du dépôt

`catalogue.contrat.json` : fichier `catalogue.csv`, UTF-8, séparateur `,`, guillemets RFC 4180, colonnes `doc_id, filename, theme, auteurs, encadrants, annee, resume, type_pdf, source_extraction`, personnes séparées par ` ; `, « une ligne par doc_id ; champ inconnu laissé vide ». Le script **lit** ces colonnes dans le contrat : un changement du contrat se répercute sans modifier le code, et une colonne qu'il ne sait pas remplir est une erreur.

| Colonne | Origine |
|---|---|
| `doc_id` | `extraction.json` |
| `filename` | `documents.json`, nom seul du champ `fichier` ; vide si le document n'y figure pas. Dans `pipeline.py` : nom du fichier déposé (D24) |
| `theme`, `auteurs`, `encadrants`, `annee`, `resume` | `champs.<nom>.valeur` ; listes jointes par ` ; ` |
| `type_pdf` | `documents.json` (`numerique` ou `scan`) ; vide si le document n'y figure pas |
| `source_extraction` | `extraction.json` (`natif`, `ocr_tesseract`, `ocr_easyocr`) |

La confiance reste dans `extraction.json`. Le catalogue du dépôt diffère de celui du CDC §8.3 (colonnes `titre` et `type memoire/autre`) : il n'y a donc pas de jointure avec la classification.

## 3. Utilisation

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>          # manifeste de la chaîne lu automatiquement
# assembler -> valider -> catalogue
python -m sous_axe_1_4_extraction.export_catalogue exporter --entrees resultats/1_4_extraction/extraction_validation.json --sortie-extraction /tmp/extraction.json --sortie-catalogue /tmp/catalogue.csv
# fusion de deux moteurs, un doc_id présent deux fois tranché par source
python -m sous_axe_1_4_extraction.export_catalogue exporter --entrees extraction_tesseract.json extraction_easyocr.json --conflit priorite --priorite natif,ocr_tesseract,ocr_easyocr --sortie-extraction extraction.json --sortie-catalogue catalogue.csv
# valider seulement, ou produire le catalogue d'un extraction.json existant
python -m sous_axe_1_4_extraction.export_catalogue valider --extraction extraction.json
python -m sous_axe_1_4_extraction.export_catalogue catalogue --extraction extraction.json --sortie-catalogue catalogue.csv
```

Options : `--sans-documents` (ne pas lire `documents.json` : pas d'appariement, colonnes `filename` et `type_pdf` vides ; à utiliser tant que le manifeste du vrai corpus n'existe pas), `--excel` (BOM UTF-8 pour Excel ; absent par défaut), `--ids-attendus` (mémoires à couvrir, un `MNM-…` par ligne), `--documents` (défaut : manifeste de la chaîne), `--schema`, `--contrat-catalogue`, `--rapport-json`, `--max-details`. Code de sortie `0` sans erreur, `1` sinon. **Le catalogue n'est pas écrit si la validation échoue**, et l'assemblage n'écrit rien en cas de conflit. Tests : `pytest ai-service/axe1/tests/test_export_catalogue.py`.

## 4. Contrôles

**Erreurs**
- non-conformité au schéma (`version_contrat`, motif `MNM-XXXXXX`, `source`, `champs` obligatoires, `valeur` et `brut`…) ;
- `auteurs` / `encadrants` qui ne sont pas des listes de chaînes ; `theme` / `annee` / `resume` qui sont des listes ;
- `confiance` hors de [0, 1], `nb_pages` < 1, `temps_cpu_s` négatif ;
- **`doc_id` en double** (garantit « une ligne par `doc_id` ») ;
- `doc_id` absent de `documents.json` (suggestion : casse, extension, ancien `DOC-<sha256[:16]>`) ;
- mémoire du jeu attendu sans extraction (avec `--ids-attendus`) ;
- à l'assemblage : même `doc_id` dans plusieurs fichiers sans règle de priorité, ou de même priorité ;
- à la relecture du CSV : encodage non UTF-8, BOM incohérent avec `--excel`, en-tête différent du contrat, nombre de colonnes incorrect, `doc_id` en double, nombre de lignes ≠ nombre de `doc_id`.

**Avertissements** : retour à la ligne ou espaces superflus dans une valeur (normalisés à l'export : NFC, espaces réduits) ; année qui n'a pas 4 chiffres ; nom contenant « ; » ; `nb_pages` différent de `documents.json` ; source `natif` sur un document `scan` ; `configuration` différente d'un fichier à l'autre ; mémoires sans extraction quand aucun jeu attendu n'est défini ; lignes sans `type_pdf`.

## 5. Hypothèses et limites

- `extraction_validation.json` n'a pas l'enveloppe du contrat (`version_contrat`) : `assembler` et `exporter` la réécrivent.
- `catalogue.csv` contient une ligne par entrée d'`extraction.json` : seuls les documents extraits (en pratique les mémoires) y figurent. Si le département attend aussi les documents « autre » ou illisibles, le contrat et le schéma ne portent pas de statut pour le dire : à trancher avec 2.3.
- Fins de ligne CRLF (RFC 4180), UTF-8 sans BOM par défaut ; `--excel` pour une ouverture directe dans Excel.
- Le `catalogue_exemple.csv` versionné vient de fixtures fictives (et du document synthétique `MNM-000001`).

## 6. Intégration du 21 décembre 2026

Essai sur les 45 mémoires de validation avec le manifeste de la chaîne : 45 documents appariés, 0 orphelin, 0 erreur, catalogue de 45 lignes, 11 cellules vides (9 résumés absents du document, 2 années non lues). Changements : manifeste par défaut lu dans `configs/axe1.yaml` au lieu de `data/documents.json` hors de l'axe, types pour mypy, `.gitattributes` pour garder les fins de ligne CRLF de la fixture (Git les convertissait, le test « octet pour octet » échouait).
