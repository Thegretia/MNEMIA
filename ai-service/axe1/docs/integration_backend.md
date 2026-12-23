# Brancher le pipeline de l'axe 1 au backend

Ce document s'adresse à l'axe 2. Il décrit le paquet `mnemia_axe1`, le résultat qu'il rend et les modifications à faire dans le backend. Il a été écrit d'après le code de `backend/` au commit `cb7311b` ; en cas d'écart avec le cahier des charges, le code du backend fait foi.

Version du pipeline : v1.2.0, avec v1.0.0 en secours. Décision : D27 du [journal](journal_decisions.md). Vue d'ensemble de l'axe : [synthese_axe1.md](synthese_axe1.md).

## 1 En bref

```python
from mnemia_axe1 import get_service

result = get_service().process(content, filename="memoire.pdf", identifier=job.id, programs=programs)
```

- `content` : les octets du fichier, comme ceux que rend `read_private_file`. Un chemin (`Path`) convient aussi.
- `result` : un dictionnaire dont les clés portent les noms des tables et des énumérations du backend.
- Rien n'est écrit sur disque, hors d'un dossier temporaire supprimé à la fin de l'appel. PostgreSQL reste la seule référence.
- Une modification prête à appliquer est fournie : [integration_backend/proposition_axe2.patch](integration_backend/proposition_axe2.patch).

## 2 Installer

```bash
pip install torch==2.14.1 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
pip install ./ai-service/axe1
apt-get install -y tesseract-ocr tesseract-ocr-fra tesseract-ocr-osd
```

L'ordre compte : sans la première ligne, pip installe PyTorch avec CUDA, soit plus de 5 Go. Le paquet contient les poids publiés (18 Mo) et `requirements-service.txt` fixe ses versions. EasyOCR, Ultralytics et PyMuPDF n'en font pas partie. Installé avec `backend/requirements-dev.txt` sous Python 3.12, il ne provoque aucun conflit (`pip check`).

Essai sur un fichier, sans base ni worker :

```bash
python -m mnemia_axe1 memoire.pdf
```

Aucune variable d'environnement n'est nécessaire. `MNEMIA_AXE1_DONNEES` ne sert qu'à la ligne de commande de l'axe 1 et aux poids YOLO privés, facultatifs.

## 3 Où l'appeler

Dans `backend/services/imports/service.py`, fonction `process_import_job`, entre `validate_pdf_content` et `_finish_job`. Le parcours d'import existant ne change pas.

1. L'API reçoit le PDF, le range et crée `DocumentSource` et `ProcessingJob`.
2. Le worker Celery lit le fichier et contrôle le PDF, comme aujourd'hui.
3. **Nouveau** : `get_service().process(...)`.
4. **Nouveau** : `_finish_job` écrit le résultat et crée la fiche préremplie, au lieu d'une fiche vide marquée `pending_axis_1`.

Les modèles se chargent une fois par processus. Le signal `worker_process_init` est le bon endroit pour le faire : le premier import n'attend pas.

## 4 Correspondance avec la base

| Clé du résultat | Destination dans le backend |
|---|---|
| `status` | `ProcessingJob.status`, mêmes valeurs que `JobStatus` |
| `error_code`, `error_message` | `ProcessingJob.error_code`, `ProcessingJob.error_message` |
| `model_versions` | `ProcessingJob.model_versions` |
| `extraction` | `ExtractionResult(job=job, document=job.document, **result["extraction"])` |
| `memory.theme`, `abstract`, `year` | arguments de `create_memory` ; `None` si le champ n'est pas trouvé |
| `memory.authors`, `memory.supervisors` | `ParticipantInput(**person)` : `full_name` et `source_text`, la ligne exacte lue |
| `memory.program_code` | `get_program_by_code` |
| `extraction.fields_normalized.<champ>` | `value`, `confidence`, `state` (`detecte`, `incertain`, `vide`) et `message` : le type `ChampRevue` de l'axe 3 |
| `extraction.zones[].zone` | `[x, y, largeur, hauteur]` en fraction de page : le type `Zone` de l'axe 3 |
| `confidence` | `Revue.confiance` de l'axe 3 : moyenne des quatre champs de couverture, 0 pour un champ vide |
| `review_reasons` | motifs à montrer au personnel : `field`, `code`, `message` |

Garanties sur les valeurs :

- l'année est un entier de 1900 à 2100, un nom fait au plus 180 caractères, comme dans `MemoryUpdate` ;
- le caractère nul, que PostgreSQL refuse, est retiré des textes ;
- un champ non trouvé vaut `None` ou une liste vide ; rien n'est inventé.

Le schéma complet est dans [`contrats/resultat_service.schema.json`](../contrats/resultat_service.schema.json), un exemple synthétique dans [integration_backend/exemple_resultat.json](integration_backend/exemple_resultat.json). Ajouter une clé ne change pas `contract_version` ; en retirer une ou changer son type la change.

## 5 Les cas à traiter

| Cas | Ce que rend le service | À faire |
|---|---|---|
| Mémoire reconnu | `succeeded`, `memory` rempli | créer la fiche, à vérifier |
| Autre document | `not_recognized`, code `not_a_memory` | pas de fiche ; garder les scores |
| Document en cause | `failed` et un code du tableau suivant | montrer `error_message` ; relancer ne sert à rien |
| Panne du service | exception `TechnicalError` | laisser remonter : la tâche Celery réessaie déjà trois fois |

| Code | Sens |
|---|---|
| `encrypted_pdf`, `empty_pdf`, `unreadable_pdf`, `unsupported_type` | mêmes codes que le backend |
| `page_too_large`, `image_too_large` | page ou image démesurée, refusée pour protéger la mémoire |
| `unreadable_image`, `image_quality` | image corrompue, ou photo trop floue, sombre, petite ou penchée ; le message contient un conseil |
| `processing_timeout` | plus de 120 secondes de traitement (`max_seconds`) |

Si v1.2.0 lève une erreur, v1.0.0 reprend le document. `model_versions.fallback_used` vaut alors `true` et un motif de revue le signale.

**À décider par l'axe 2** : un mémoire classé « autre » par erreur n'a pas de fiche. L'écran de revue prévoit un état `non_reconnu` avec saisie manuelle ; pour s'en servir, il faut créer une fiche vide dans ce cas.

## 6 Confiance et revue

`reading_confidence` est la confiance de lecture : celle de Tesseract, ou 1 pour un texte natif. `confidence` estime la probabilité que le champ soit exact. Elle tient compte du champ, du support et des anomalies visibles, comme un nom d'un seul mot.

Calibration sur 34 vrais mémoires et 133 champs, chaque document jugé sans avoir servi au calcul :

| | Confiance de lecture, seuil 0,7 | Confiance calibrée, seuil 0,8 |
|---|---|---|
| Erreurs signalées au personnel | 11 % | 39 % |
| Champs exacts signalés à tort | 0,9 % | 1,7 % |
| Moyenne sur les textes natifs, exactitude réelle de 0,888 | 1,000 | 0,887 |
| Score de Brier (0 est parfait) | 0,116 | 0,097 |

**61 % des erreurs ne sont donc pas signalées.** Un champ « détecté » n'est pas un champ vérifié : toute fiche reste à vérifier. L'effectif est faible et la vérité annotée n'a pas été relue par une personne ; les coefficients de `configs/confiance.yaml` sont à recalculer quand le personnel aura corrigé de vraies fiches (`python -m donnees_reelles.calibrer_confiance`). La confiance du résumé est une valeur prudente, non calibrée.

La filière n'est cherchée que parmi celles passées dans `programs`. Avec les 29 filières de démonstration du backend, 37 documents sur 69 en reçoivent une, toutes conformes à la ligne lue. Les autres n'en citent pas, ou citent une option absente de la table, comme « Cybersécurité et Cyberdéfense » ou « Génie Informatique ». L'état est toujours `incertain`.

## 7 Déploiement

| Mesure, 2 cœurs à 2,3 GHz, sans carte graphique | Valeur |
|---|---|
| Mémoire du processus de lecture | 1,0 Go en pointe, dont environ 0,5 Go pour PyTorch |
| Démarrage du processus | 3 à 4 s ; jusqu'à 40 s la première fois, disque froid |
| PDF numérique (52 documents) | 0,7 s en médiane, 3,5 s au plus |
| PDF scanné (17 documents) | 5,7 s en médiane, 7,2 s au plus |

Le service Render gratuit offre 512 Mo pour l'API et le worker réunis : le pipeline n'y tient pas. Le patch prévoit donc :

- une image à part pour le worker (`backend/Dockerfile.worker`), construite depuis la racine du dépôt, car `ai-service/` est hors du contexte `./backend` ;
- une tâche à la fois (`--concurrency=1`), 2 Go de mémoire, et une limite dure de 300 secondes au cas où un PDF bloquerait le calcul ;
- un réglage `AXE1_ENABLED`, faux par défaut : sans lui, l'import se comporte exactement comme aujourd'hui, y compris sur Render.

Dans un même processus, les appels simultanés passent un par un. Pour aller plus vite, ajouter des workers et compter 1 Go pour chacun.

## 8 Appliquer la proposition

```bash
git switch -c axe2/integration-axe1
git apply ai-service/axe1/docs/integration_backend/proposition_axe2.patch
```

Le patch touche `backend/` et `docker-compose.yml` : il appartient à l'axe 2 de le relire, de l'adapter et de l'ouvrir en pull request. L'axe 1 n'a rien modifié dans ces dossiers.

Pour savoir que cela marche, importer quatre fichiers :

1. un mémoire numérique et un mémoire scanné : deux fiches « à vérifier » préremplies ;
2. une facture : tâche `not_recognized`, aucune fiche ;
3. un PDF abîmé : tâche `failed` avec un message ;
4. relancer une tâche déjà finie : toujours deux fiches.

## 9 Autres fonctions

| Fonction | Usage dans le backend |
|---|---|
| `read_pages(content)` | texte page par page, natif ou par OCR, au format d'`IndexPagesRequest` (`pages`, `model_versions`). Résout le cas `ocr_required` du chatbot. Un scan de 30 pages demande 56 s : à lancer dans une tâche à part. |
| `read_cover(content)` | `{"texte", "annee"}`, la forme de `lire_page` dans `backend/services/lecture_page.py`, pour la recherche par page. Demande PyTorch dans le processus de l'API, ou un passage par le worker. |
| `info()` | versions chargées, pour un contrôle de santé |

Ces deux lectures lèvent `DocumentError` (`code`, `message`, à importer de `mnemia_axe1`) quand le document est en cause.

Le pipeline accepte aussi les photos JPG et PNG : page redressée, qualité contrôlée, refus avec un conseil. L'import du backend n'accepte aujourd'hui que des PDF ; l'ouvrir aux photos demande de modifier `stage_pdf_upload`.

## 10 Ce qui a été vérifié, et ce qui ne l'est pas

Vérifié le 24 décembre 2026 :

- patch appliqué à `cb7311b` : 214 tests du backend réussis, dont 4 nouveaux ; 84 tests ignorés, faute de PostgreSQL ;
- vrai worker Celery avec Redis et SQLite : un scan, un PDF numérique, un autre document et un PDF abîmé rendent les quatre états attendus ;
- 129 documents passés dans v1.2.0 et v1.0.0 avant et après ce travail : prédictions, extractions, catalogues et files de vérification identiques.

Non vérifié :

- la construction des images Docker et l'enregistrement dans PostgreSQL ;
- la précision de la classification sur de vrais documents « autre » ;
- le contrôle des photos sur de vraies photographies : seules des photos simulées ont servi. Le redressement donne 75 champs exacts sur 80, contre 72 sans lui, un écart trop faible pour conclure.

## 11 Données personnelles

Une fiche contient des noms. Le service ne journalise que l'identifiant de la tâche, le statut et la durée. Ne pas écrire `result` dans les journaux, ne pas l'envoyer à un service externe et ne pas copier de vrais documents dans le dépôt.
