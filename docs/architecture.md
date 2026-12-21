# Architecture

La plateforme compte trois axes : l'axe 1 (pipeline IA), l'axe 2 (serveur, base et API) et l'axe 3 (interface). Cette page décrit l'architecture de l'axe 1 et son point de contact avec les autres axes ; les parties des axes 2 et 3 sont rédigées par leurs équipes.

## 1 Pipeline IA de l'axe 1

Code : `ai-service/axe1/`. Point d'entrée unique : `python -m integration_recette.pipeline --entree <dossier de PDF> --sortie <dossier>`.

| Étape | Module | Entrée | Sortie | Méthode de la version figée |
|---|---|---|---|---|
| Ingestion | `integration_recette/pipeline.py` | PDF | images des deux premières pages, type numérique ou scan | rendu à 150 dpi (pypdfium2), couche texte de la page 1 |
| Classification | `sous_axe_1_2_classification/` | image de couverture et texte | score image, score texte, score fusionné, label | branche texte et branche image, moyenne pondérée, seuil réglé sur les prédictions hors pli |
| Détection | `sous_axe_1_3_detection/` | image de couverture | quatre boîtes THEME, AUTEURS, ENCADRANTS, ANNEE | heuristique de mise en page ; YOLOv8n mesuré en alternative |
| Extraction | `sous_axe_1_4_extraction/` | boîtes, couche texte ou image | champs normalisés, résumé, confiance | texte natif si présent, sinon Tesseract avec normalisation du fond et marge de 0,005 |
| Catalogue | `integration_recette/pipeline.py` | extractions | `catalogue.csv`, `predictions.json`, `extraction.json`, `temps.json`, `erreurs.json` | contrat de `docs/contrat-donnees.md` |

Chaque modalité est lue à part : si le texte est illisible, la décision passe à l'image seule avec son propre seuil, et le document part dans la file de vérification. Un PDF corrompu est consigné dans `erreurs.json` sans arrêter le lot.

## 2 Versions de modèles et boucle contrôlée

Les poids d'une version sont publiés dans `ai-service/axe1/modeles_publies/<version>/`, décrits par `version.json` avec leurs empreintes SHA-256. Le pipeline charge la version active du registre privé quand il existe, sinon la version publiée.

L'ajout d'un document au catalogue ne modifie aucun poids. Une modification de poids suit une boucle humaine : file de vérification des pages à faible confiance, corrections versionnées, réentraînement par script, promotion seulement si le nouveau modèle bat l'ancien sur la référence figée et le jeu de régression, sur décision nominative, avec retour arrière possible (`integration_recette/boucle_controlee/`).

## 3 Données

| Jeu | Contenu | Emplacement |
|---|---|---|
| Corpus synthétique | 572 documents générés, dont 82 au test scellé | hors dépôt (`MNEMIA_AXE1_DONNEES`), régénérable par script |
| Test scellé | archive chiffrée, empreintes publiées | hors dépôt ; empreintes dans `ai-service/axe1/sous_axe_1_1_corpus/scelle/` |
| Vrais mémoires du département | PDF collectés sous supervision du département | Drive privé ; seuls des agrégats anonymes entrent dans le dépôt |

## 4 Contact avec l'axe 2

L'axe 2 appelle le pipeline sur un dossier ou un fichier et importe `catalogue.csv` ou `extraction.json` ; chaque fiche importée prend le statut « à vérifier ». Le détail est dans `ai-service/axe1/docs/guide_integration_axes_2_3.md`.

## 5 Limites

- Les choix de modèles ont été mesurés sur le corpus synthétique ; leur validité sur les vrais mémoires est mesurée à part (`ai-service/axe1/docs/protocole_donnees_reelles.md`).
- La chaîne ne lit que les deux premières pages pour classer et détecter, et cherche le résumé dans les dix premières.
- Calcul sur CPU seulement : 0,30 s par page en moyenne en validation (n = 98).

# Architecture — recherche lexicale (sous-axe 2.4)

Décision de la fiche : **PostgreSQL seul** (option 1). Pas de moteur dédié tant qu'une mesure ne le justifie pas.

```
GET /memoires ─► api/routers/memories.py          (court : HTTP, audit des refus)
                   └► services/search/service.py   orchestration
                        ├ params.py      validation (chaînes brutes → filtres typés)
                        ├ preprocess.py  q → mots-clés pondérés + critères   (fonction pure)
                        ├ visibility.py  droits → condition SQL              (source unique)
                        └ query.py       WHERE + score ts_rank_cd + pagination
```

- **Normalisation** : `backend/domain/text.py` (minuscules, accents, apostrophes, élisions). Vocabulaire versionné dans `backend/domain/search_vocabulary.py`.
- **Index** : migration `0002_memory_search` — configuration `mnemia_fr` (`french` + `unaccent`), colonne générée `memories.search_vector` (thème poids A, résumé poids B), index GIN. Absente de l'ORM : `alembic/env.py` la masque à `alembic check`.
- **Droits** : personnel = tout ; sinon publié ET (accès normal OU embargo strictement passé, jour de Douala). Jamais appliqués après la pagination.
- **Score** : Σ poids × `ts_rank_cd` + 0,5 × poids si un nom de participant correspond (mot ≥ 3 caractères). Un seul calcul lexical par champ.
- **Requêtes SQL par recherche** : constantes (indépendantes du nombre de résultats).
