# Guide d'intégration de l'axe 1 pour les axes 2 et 3

Version livrée : v0.5.0, commit de la branche Linamou-Lot-scanné-lisible-et-paramètres-ocr. Ce guide décrit comment appeler le pipeline d'IA, ce qu'il renvoie et ce qui n'est pas encore mesuré. Les chiffres cités viennent des fichiers de `resultats/`.

> **Remplacé pour le backend** par [integration_backend.md](integration_backend.md) (D27, 24 décembre 2026). Ce guide reste valable pour la ligne de commande et les fichiers du contrat.

> Mise à jour du 23 décembre 2026 (D26). La version principale est v1.2.0, avec v1.0.0 en secours. Pour un envoi : `executer([chemin], dossier_sorties, charger_configuration())`, sans `version`, puis lire `catalogue.csv` ou `extraction.json`. Trois cas à prévoir : une ligne au catalogue ; aucune ligne et `label_predit` à `autre` dans `predictions.json` ; aucune ligne et le motif dans `erreurs.json`. Un document repris par le secours est cité dans `predictions.json`, clé `modeles.secours`. `MNEMIA_AXE1_DONNEES` désigne un dossier privé, persistant et accessible en écriture : le registre des identifiants y est créé. Ne pas y copier un registre de modèles où v1.0.0 est active : elle remplacerait la version principale.

> Mise à jour du 21 décembre 2026. Depuis v1.0.0, aucune copie de poids ni registre n'est nécessaire, `python -m integration_recette.pipeline --entree <dossier> --sortie <dossier>` suffit depuis un clone neuf. L'entrée accepte aussi les images JPG et PNG. Règles des vraies couvertures : voir [pipeline_vrais_memoires.md](pipeline_vrais_memoires.md). Le contrat des sorties ne change pas ; une boîte de détection peut porter une clé facultative `ancrage`. Les sections 1, 2, 3 et 5 décrivent l'installation historique de v0.5.0.

## 1 Ce que l'axe 1 fournit

Un pipeline qui prend des PDF et écrit quatre fichiers : `predictions.json`, `extraction.json`, `catalogue.csv` et `temps.json`. Les trois premiers suivent les schémas du dossier `contrats/` (version de contrat `1.0`). Le pipeline ne lit que la couverture et la page suivante de chaque PDF. Il ne modifie aucun poids : l'ajout d'un document est automatique et sans réentraînement.

Composants de v0.5.0 : détection des zones par heuristique de mise en page, OCR Tesseract avec normalisation du fond et marge de recadrage de 0,005, classification par TF-IDF avec régression logistique (texte) et pixels avec régression logistique (image).

## 2 Installation sur une machine neuve

Python `3.12` ou plus récent, Tesseract 5 avec la langue française.

```
sudo apt-get install -y tesseract-ocr tesseract-ocr-fra
pip install -r ai-service/axe1/requirements.txt
export MNEMIA_AXE1_DONNEES=/chemin/vers/donnees_axe1
mkdir -p "$MNEMIA_AXE1_DONNEES/modeles"
cp -r ai-service/axe1/modeles_publies/v0.5.0 "$MNEMIA_AXE1_DONNEES/modeles/"
cd ai-service/axe1
python -m integration_recette.figer_version --version v0.5.0
python -m integration_recette.boucle_controlee.gerer_registre promouvoir-initiale --version v0.5.0 --valide-par "Nom du responsable"
```

Le pipeline lit les modèles et le registre dans le dossier désigné par `MNEMIA_AXE1_DONNEES`, pas dans le dépôt. Les deux dernières commandes créent le registre des versions ; la promotion est une décision humaine, le nom donné est enregistré. Cette procédure n'a pas été rejouée sur une machine vierge avant la rédaction de ce guide : la première exécution doit se faire en présence de l'équipe de l'axe 1.

## 3 Appel du pipeline

```
cd ai-service/axe1
python -m integration_recette.pipeline --entree dossier_pdf --sortie dossier_sorties --version v0.5.0
```

Depuis Python, la fonction `integration_recette.pipeline.executer(chemins, sortie, configuration, version, alimenter_file)` fait le même travail. Pour un worker Celery, appeler cette fonction avec une liste d'un PDF par tâche.

Contraintes d'entrée :

- le `doc_id` est lu dans le nom du fichier (`MNM-000123.pdf`, motif `MNM-` suivi de six chiffres). Un PDF dont le nom ne porte pas d'identifiant n'est pas traité : il est listé dans `erreurs.json` (`IdentifiantHorsContrat`). Pour des documents réels déposés sous leur nom d'origine, l'option `--registre <dossier privé>/registre_identifiants.json` leur attribue un identifiant `MNM-4xxxxx` d'après leur contenu (deux copies exactes reçoivent le même) ; le registre reste privé. Avec `--version v1.2.0`, cette numérotation est automatique, y compris pour plusieurs tâches Celery sur la même machine (D25) ;
- les PDF et les images JPG et PNG sont traités ; une image est convertie en PDF d'une page ;
- l'axe 1 ne contrôle pas la taille de 50 Mo ni le type MIME : ces contrôles appartiennent à l'API.

## 4 Sorties et correspondance avec la base PostgreSQL

| Sortie | Champ | Usage côté application |
|---|---|---|
| `predictions.json` | `classification.label_predit` (`memoire` ou `autre`) | `autre` donne l'état technique NON_RECONNU ; aucune fiche mémoire n'est créée |
| `predictions.json` | `classification.score_fusion`, `seuil`, `modalites` | information de revue, jamais un critère de publication |
| `predictions.json` | `detection.boites` (classes THEME, AUTEURS, ENCADRANTS, ANNEE) | affichage de la comparaison avec la page de garde |
| `extraction.json` | `champs.<nom>.valeur`, `brut`, `confiance` | `valeur` alimente la fiche proposée, `brut` alimente `theme_brut`, `auteurs_bruts`, `encadrants_bruts` |
| `extraction.json` | `source` (`natif`, `ocr_tesseract`, `ocr_easyocr`) | provenance de l'extraction |
| `extraction.json` | `temps_cpu_s`, `nb_pages` | suivi du traitement |
| `catalogue.csv` | colonnes du fichier `contrats/catalogue.contrat.json` | export du catalogue, UTF-8, personnes séparées par un point-virgule entouré d'espaces. Depuis D24, `filename` (nom du fichier déposé) suit `doc_id` : lire les colonnes par leur nom, pas par leur position |

Règles à respecter dans l'application : toute fiche issue du pipeline est créée à l'état « à vérifier » (RG02) ; un champ vide reste vide (RG06) ; auteurs et encadrants sont des listes enregistrées séparément (RG05). La file de vérification (`boucle/file_verification.jsonl` dans le dossier de données) reçoit les champs dont la confiance est inférieure à 0,7 ; l'interface de revue peut s'en servir pour trier les fiches à contrôler en priorité.

## 5 Performances mesurées

Mesures en validation sur 98 documents synthétiques, processeur Intel Xeon à 2,30 GHz, 4 processeurs logiques, sans GPU (`resultats/recette/mesure_o5_validation.json`) :

- temps par page : 0,303 s en moyenne, intervalle de confiance à 95 % de 0,225 à 0,381 s, maximum 1,411 s ;
- temps par document : 1,173 s en moyenne, maximum 4,633 s ;
- l'objectif O5 est de 30 s par page ; le test scellé reste à mesurer.

Au premier appel, le chargement des modèles ajoute un délai qui n'est pas inclus dans ces chiffres : charger les modèles une fois par worker.

## 6 Ce qui n'est pas livré ou pas mesuré

- Les objectifs O1, O2, O3 et O5 n'ont pas été mesurés sur le test scellé. Les valeurs de validation sont dans `docs/rapport_axe1.pdf`.
- Tout le corpus est synthétique. Les résultats ne garantissent rien sur de vrais mémoires, en particulier pour la détection par heuristique, taillée pour les gabarits du générateur.
- Les poids du GRU et de MobileNetV3 ne sont pas dans le dépôt ; seuls ceux de la configuration retenue le sont.
- La recherche par image ou par page (BF09) n'est pas fournie par l'axe 1 : la signature de couverture et la classification sont réutilisables, mais l'index et l'appariement restent à construire.
- Le résumé est copié depuis la section « Résumé » quand elle existe, sinon laissé vide. Rien n'est généré.
- L'indexation en passages et le chatbot ne font pas partie de l'axe 1.

## 7 Licences

YOLOv8n et ses poids relèvent de la licence AGPL-3.0. La version v0.5.0 n'utilise pas YOLOv8n : l'heuristique, sous licence permissive, a été retenue par la règle de décision. Ne pas ajouter YOLOv8n à un service déployé sans décision écrite de l'équipe. Détails dans `docs/licences.md`.

## 8 Données

Le dépôt ne contient aucun document réel et aucune donnée nominative. Les PDF importés par l'application ne doivent jamais être copiés dans le dépôt. Pour tout document réel, l'accord écrit de l'enseignante couvrant le traitement, l'indexation du texte intégral et la conservation reste à obtenir.
