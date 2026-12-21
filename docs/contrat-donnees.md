# Contrat de données

Ce document décrit les fichiers d'échange produits par l'axe 1 (pipeline IA) et lus par les axes 2 et 3. Les schémas JSON font foi : ils sont versionnés dans `ai-service/axe1/contrats/` et chaque écriture est validée contre eux (`commun/fichiers_json.ecrire_json`). Version du contrat : `1.0`, gelée. Toute modification exige l'accord écrit des équipes concernées et une nouvelle version du contrat.

## 1 Règles communes

| Règle | Contenu |
|---|---|
| Identifiant | `doc_id` de la forme `MNM-` suivi de 6 chiffres, stable d'un fichier à l'autre ; les documents réels reçoivent le leur d'un registre privé, hors dépôt |
| Encodage | UTF-8 ; JSON indenté ; CSV séparé par des virgules, guillemets RFC 4180 |
| Champ absent | chaîne vide ou liste vide, jamais une valeur inventée (règle RG06 du cahier des charges) |
| Personnes multiples | liste dans le JSON ; dans le CSV, noms séparés par ` ; ` |
| Coordonnées des boîtes | pixels de l'image de la page rendue à 150 dpi, origine en haut à gauche, `x0 < x1` et `y0 < y1` |
| Classes de zones | `THEME`, `AUTEURS`, `ENCADRANTS`, `ANNEE` |
| Données nominatives | jamais dans le dépôt : seuls les schémas, des exemples synthétiques et des agrégats y figurent |

## 2 Fichiers

| Fichier | Producteur et lecteurs | Contenu par document | Schéma |
|---|---|---|---|
| `documents.json` | 1.1, lu par tous | `doc_id`, `fichier`, `sha256`, `type_pdf` (`numerique` ou `scan`), `label` (`memoire` ou `autre`), `sous_type`, `annee`, `nb_pages`, `pages` (image, dimensions, empreinte), `provenance`, `groupe` facultatif | `documents.schema.json` |
| `annotations.json` | 1.1, lu par 1.2 et 1.3 | `doc_id`, `label`, `page`, `largeur`, `hauteur`, `boites` (classe, x0, y0, x1, y1), `champs` (theme, auteurs, encadrants, annee, resume), `page_resume` | `annotations.schema.json` |
| `transcriptions.json` | 1.1, lu par 1.2 (GRU) | texte par page, `source` (`synthetique`, `manuelle`, `ocr`), champs de vérité, `sha256_texte` | `transcriptions.schema.json` |
| `predictions.json` | 1.2 et 1.3, lu par 1.4 et l'intégration | `classification` (score_cnn, score_texte, score_fusion, seuil, label_predit, modalites) et, pour les mémoires, `detection` (page, méthode, boîtes avec confiance) | `predictions.schema.json` |
| `extraction.json` | 1.4, lu par l'intégration et l'axe 2 | `source` (`natif`, `ocr_tesseract`, `ocr_easyocr`), `nb_pages`, `temps_cpu_s`, `champs` : pour chacun `valeur`, `brut` et `confiance` | `extraction.schema.json` |
| `catalogue.csv` | intégration, lu par l'axe 2 et le département | colonnes `doc_id`, `theme`, `auteurs`, `encadrants`, `annee`, `resume`, `type_pdf`, `source_extraction` | `catalogue.contrat.json` |

Le champ `theme` correspond au titre du mémoire tel qu'il figure sur la page de garde. `modalites` indique les branches réellement utilisées : `image` seule quand le texte est illisible, `texte` seul quand l'image manque.

## 3 Règles d'intégrité

1. Chaque `doc_id` de `predictions.json`, `extraction.json` et `catalogue.csv` existe dans le lot traité ; un PDF illisible est listé dans `erreurs.json` et n'arrête pas le lot.
2. Un document n'a de bloc `detection` et de ligne d'extraction que s'il est classé `memoire`.
3. Le test scellé n'apparaît dans aucun fichier d'entraînement ni de réglage ; ses fichiers ne sont produits qu'une fois, lors de l'évaluation finale.
4. Les poids de modèles sont désignés par leur empreinte SHA-256 dans `ai-service/axe1/modeles_publies/<version>/version.json` ; un fichier dont l'empreinte diffère n'est pas chargé.

## 4 Statuts

L'axe 1 ne publie aucune fiche. Toute fiche produite par le pipeline entre dans la plateforme avec le statut « à vérifier » (règle RG02) ; les champs de confiance inférieure à 0,7 sont en plus inscrits dans la file de vérification humaine de l'axe 1.

## 5 Compatibilité

Les lecteurs doivent ignorer les clés inconnues. L'ajout d'une clé facultative ne change pas la version du contrat ; le retrait ou le changement de type d'une clé, ou d'une colonne du CSV, crée une version majeure.

# Contrat de données — recherche (sous-axe 2.4)

1. **`people.normalized_name` = `backend.domain.text.normalize_text(full_name)`.** La recherche par nom compare des mots normalisés avec cette colonne ; toute autre écriture rend la personne introuvable. Pour créer ou retrouver une personne, passer par `backend.db.repositories.get_or_create_person`, qui applique cette règle.
2. `memories.search_vector` est calculée par PostgreSQL à partir de `theme` et `abstract` ; ne jamais l'écrire.
3. Codes de filière : comparés sans tenir compte de la casse.
4. Statuts exposés : `a_verifier`, `publie`, `depublie`, `archive` ; accès : `normal`, `confidentiel`, `embargo`.
5. `backend/db/schema.sql` est généré depuis l'ORM : il **ne contient pas** `search_vector` (ne pas le régénérer pour ce changement).

# Contrat de données — catalogue (sous-axe 2.2)

Les services lisent et écrivent les fiches avec `backend.db.repositories`. Ces fonctions font des `flush`, jamais de `commit` : le service appelant valide la transaction, écrit le journal et contrôle les droits.

| Fonction | Usage |
|---|---|
| `create_memory` | Crée une fiche `needs_review` / `not_reviewed`, même incomplète. À utiliser par l'import. |
| `update_memory` | Modifie seulement les champs fournis et annule la vérification. Refuse une fiche publiée. |
| `get_memory`, `list_memories` | Lecture avec filière et participants. Aucun droit appliqué. |
| `set_participants` | Remplace les auteurs ou les encadrants, dans l'ordre donné. |
| `missing_fields` | Champs vides à compléter. |
| `get_or_create_person`, `get_program_by_code` | Personne par nom normalisé ; filière par code, sans tenir compte de la casse. |

Exemple pour l'import :

```python
from backend.db import repositories as catalog

memory = catalog.create_memory(
    session,
    theme=None,  # non lu : reste vide
    year=2025,
    authors=[catalog.ParticipantInput("NANA Jean-Paul", source_text="Par : NANA Jean-Paul")],
    supervisors=["Dr Mbida"],
)
session.commit()
```

1. **Un champ non trouvé vaut `null`**, jamais une valeur par défaut. `theme` peut donc être `null` dans les réponses destinées au personnel ; `missing_fields` (routes `/staff/memories`) liste ce qui manque.
2. Le thème est obligatoire pour approuver une fiche. La base refuse une fiche publiée sans thème.
3. `memory_participants.source_text` garde le texte exact lu sur la page de garde ; il survit à un réordonnancement.
