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
| `contrats/extraction.schema.json`, `contrats/catalogue.contrat.json` | contrats du dépôt, **non modifiés** |

Dépendance : `jsonschema`.

## 2. Ce que fixe le contrat du dépôt

`catalogue.contrat.json` : fichier `catalogue.csv`, UTF-8, séparateur `,`, guillemets RFC 4180, colonnes `doc_id, theme, auteurs, encadrants, annee, resume, type_pdf, source_extraction`, personnes séparées par ` ; `, « une ligne par doc_id ; champ inconnu laissé vide ». Le script **lit** ces colonnes dans le contrat : un changement du contrat se répercute sans modifier le code, et une colonne qu'il ne sait pas remplir est une erreur.

| Colonne | Origine |
|---|---|
| `doc_id` | `extraction.json` |
| `theme`, `auteurs`, `encadrants`, `annee`, `resume` | `champs.<nom>.valeur` ; listes jointes par ` ; ` |
| `type_pdf` | `documents.json` (`numerique` ou `scan`) ; vide si le document n'y figure pas |
| `source_extraction` | `extraction.json` (`natif`, `ocr_tesseract`, `ocr_easyocr`) |

La confiance reste dans `extraction.json`. Le catalogue du dépôt diffère de celui du CDC §8.3 (colonnes `titre` et `type memoire/autre`) : il n'y a donc pas de jointure avec la classification.

## 3. Utilisation

```powershell
# sans manifeste réel : extraction du dépôt, type_pdf vide (catalogue provisoire)
python ai-service/axe1/sous_axe_1_4_extraction/export_catalogue.py exporter --entrees ai-service/axe1/resultats/1_4_extraction/extraction_validation.json --sortie-extraction extraction.json --sortie-catalogue catalogue.csv --sans-documents

# démonstration sur les fixtures
python ai-service/axe1/sous_axe_1_4_extraction/export_catalogue.py exporter --entrees ai-service/axe1/tests/fixtures/extraction/extraction_valide.json --sortie-extraction extraction.json --sortie-catalogue catalogue.csv --documents ai-service/axe1/tests/fixtures/extraction/documents_exemple.json

# avec le manifeste réel (une seule ligne en PowerShell) : assembler -> valider -> catalogue (une seule ligne en PowerShell)
python ai-service/axe1/sous_axe_1_4_extraction/export_catalogue.py exporter --entrees ai-service/axe1/resultats/1_4_extraction/extraction_validation.json --sortie-extraction extraction.json --sortie-catalogue catalogue.csv --documents data/documents.json

# plusieurs fichiers à fusionner (un doc_id présent deux fois : erreur, ou tranché par source)
... exporter --entrees extraction_tesseract.json extraction_easyocr.json --conflit priorite --priorite natif,ocr_tesseract,ocr_easyocr ...

# valider seulement / produire le catalogue d'un extraction.json existant
python .../export_catalogue.py valider --extraction extraction.json --documents data/documents.json
python .../export_catalogue.py catalogue --extraction extraction.json --sortie-catalogue catalogue.csv --documents data/documents.json
```

Options : `--sans-documents` (ne pas lire `documents.json` : pas d'appariement, colonne `type_pdf` vide ; à utiliser tant que le manifeste du vrai corpus n'existe pas), `--excel` (BOM UTF-8 pour Excel ; absent par défaut), `--ids-attendus` (mémoires à couvrir, un `MNM-…` par ligne), `--documents` (défaut `data/documents.json`), `--schema`, `--contrat-catalogue`, `--rapport-json`, `--max-details`. Code de sortie `0` sans erreur, `1` sinon. **Le catalogue n'est pas écrit si la validation échoue**, et l'assemblage n'écrit rien en cas de conflit. Tests : `pytest ai-service/axe1/tests/test_export_catalogue.py`.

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

- Le fichier `extraction_validation.json` n'a été vu que sur ses ~40 premières lignes (un document) ; le reste du fichier n'a pas été contrôlé. L'extrait ne montre pas `version_contrat` : si le fichier ne l'a pas, la validation signalera l'erreur, et `assembler` / `exporter` réécrivent le fichier avec l'enveloppe correcte.
- `catalogue.csv` contient une ligne par entrée d'`extraction.json` : seuls les documents extraits (en pratique les mémoires) y figurent. Si le département attend aussi les documents « autre » ou illisibles, le contrat et le schéma ne portent pas de statut pour le dire : à trancher avec 2.3.
- Fins de ligne CRLF (RFC 4180), UTF-8 sans BOM par défaut ; `--excel` pour une ouverture directe dans Excel.
- Le `catalogue_exemple.csv` versionné vient de fixtures fictives (sauf le document `MNM-000001`, extrait réel). Le vrai `catalogue.csv` se produit en lançant la commande `exporter` sur les fichiers du dépôt ; je n'ai pas eu accès à `documents.json` ni au fichier d'extraction complets.
