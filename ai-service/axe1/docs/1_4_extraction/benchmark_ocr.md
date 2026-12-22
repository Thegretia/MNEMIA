# Benchmark OCR sur CPU : Tesseract contre EasyOCR

Tâche du 19 décembre 2026, sous-axe `1.4` (OCR et extraction) : préparer l'environnement et mesurer le temps de Tesseract et d'EasyOCR sans GPU, avec un benchmark reproductible.

Fichiers de la tâche :

| Fichier | Rôle |
|---|---|
| `sous_axe_1_4_extraction/environnement_ocr.py` | force le CPU, vérifie Tesseract et EasyOCR, écrit `environnement_ocr.json` |
| `sous_axe_1_4_extraction/benchmark_ocr.py` | génère le jeu, chronomètre les deux moteurs, écrit JSON, CSV et tableau Markdown |
| `tests/test_benchmark_ocr.py` | 13 tests dont un test réel de Tesseract (ignoré si Tesseract est absent) |
| `docs/1_4_extraction/benchmark_ocr.md` | ce document |

## 1 Comprendre en cinq minutes

**Ce que l'on cherche.** L'objectif O5 impose de traiter une page en 30 secondes au plus, sans GPU. Le pipeline lit la couverture avec un moteur OCR. Avant de choisir le moteur, il faut savoir combien de temps chacun met réellement sur un ordinateur d'étudiant.

**Analogie du chronométrage de deux lecteurs.** Tesseract ressemble à un lecteur qui connaît bien l'alphabet et déroule les lignes une à une. EasyOCR fonctionne en deux temps : un réseau (CRAFT) cherche d'abord où se trouve le texte, puis un second réseau (CRNN) lit chaque morceau. Deux étapes avec des réseaux de neurones coûtent plus cher sur CPU, et c'est ce que le benchmark doit chiffrer.

Pour comparer honnêtement deux coureurs, on les fait partir du même point, sur la même piste, avec la même météo, et on répète la course. Le benchmark applique la même règle : même machine, mêmes pages, mêmes réglages, plusieurs répétitions, et tout est consigné pour qu'un camarade puisse refaire la course.

## 2 Protocole et justification de chaque choix

| Choix | Raison |
|---|---|
| CPU forcé (`CUDA_VISIBLE_DEVICES` vide) et 1 fil par défaut | L'objectif O5 est « sans GPU ». Un fil donne des temps comparables d'une machine à l'autre ; `--fils 4` mesure le gain du parallélisme |
| Jeu synthétique déterministe (graine fixée) | Le corpus réel n'est pas dans le dépôt et contient des noms (niveau N2) : il ne peut pas être poussé sur GitHub. Avec la même graine, le contenu textuel est identique chez tous |
| Deux modes, `zones` et `page_entiere` | `zones` imite le pipeline (quatre recadrages par couverture). `page_entiere` donne une borne pessimiste et sert de repère |
| Premier appel mesuré à part, puis échauffement écarté | EasyOCR charge ses modèles au premier appel (plusieurs secondes). Mélanger ce coût unique aux appels suivants fausserait le temps par page |
| Répétitions alternées entre les pages | Évite qu'un ralentissement passager de la machine touche une seule page |
| Médiane des répétitions par page, puis résumé sur les pages | Répéter trois fois la même page ne fait pas trois pages indépendantes. L'intervalle de confiance porte donc sur les pages, pas sur les répétitions |
| Médiane plutôt que moyenne comme valeur centrale | Un pic isolé (système, mémoire) déplace la moyenne, pas la médiane |
| Verdict O5 sur le temps écoulé | C'est la durée que l'utilisateur attend. Sous Windows le temps CPU des sous-processus (Tesseract) n'est pas mesurable ; le JSON l'indique (`cpu_enfants_mesure`) |
| CER mesuré en plus du temps | Un moteur rapide qui lit mal ne sert à rien. Le CER (taux d'erreur de caractères) est calculé avec `commun.metriques`, comme dans le reste du dépôt |
| Aucun texte lu dans les résultats | Règle RG12 : seuls des agrégats et des identifiants sont écrits |
| Moteur en échec ou absent : signalé, jamais bloquant | Même esprit que EX07 : un échec ne doit pas faire perdre la mesure de l'autre moteur |

Les réglages Tesseract et EasyOCR viennent de `configs/axe1.yaml` (`langue_tesseract`, `psm_tesseract`, `langues_easyocr`), donc le benchmark mesure la configuration réellement utilisée par le pipeline.

## 3 Préparer l'environnement

**Version de Python.** Le dépôt demande Python `3.12` ou plus et ses dépendances ont été vérifiées sous `3.13`. Les roues de PyTorch et d'EasyOCR ne sont pas garanties pour les versions les plus récentes de Python : créez un environnement virtuel dédié en `3.12` ou `3.13`.

```bash
python -m venv .venv
.venv/bin/pip install -r ai-service/axe1/requirements.txt
```

Sous Windows, activez l'environnement avec `.venv\Scripts\activate`.

**Tesseract 5 avec le français.**

- Linux : `sudo apt-get install -y tesseract-ocr tesseract-ocr-fra`
- Windows : installeur Tesseract de UB Mannheim, en cochant la langue française. Si `tesseract` n'est pas dans le PATH, définir `TESSERACT_CMD` avec le chemin complet de `tesseract.exe`.

**EasyOCR (une seule fois, avec connexion).** Les modèles se téléchargent au premier usage. Comme la connexion est limitée, téléchargez-les une fois puis partagez le dossier `~/.EasyOCR` par clé USB (la variable `EASYOCR_MODULE_PATH` permet normalement de le déplacer).

```bash
python -m sous_axe_1_4_extraction.environnement_ocr --telecharger-easyocr
```

**Vérifier.** Toutes les commandes se lancent depuis `ai-service/axe1`.

```bash
python -m sous_axe_1_4_extraction.environnement_ocr
```

Le module affiche l'état de chaque moteur avec un message de correction en français, et écrit `resultats/1_4_extraction/environnement_ocr.json`. Le code de sortie est 1 si Tesseract est inutilisable (EasyOCR reste facultatif).

## 4 Lancer le benchmark

```bash
python -m sous_axe_1_4_extraction.benchmark_ocr
```

Réglages utiles :

| Option | Effet | Défaut |
|---|---|---|
| `--pages N` | nombre de pages | 10 |
| `--repetitions R` | répétitions par page | 3 |
| `--echauffement E` | appels écartés après le premier | 2 |
| `--fils F` | fils de calcul | 1 |
| `--moteurs tesseract easyocr` | moteurs mesurés | les deux |
| `--graine S` | graine du jeu synthétique | graine globale de la configuration |
| `--propre` | pages sans rotation ni bruit | désactivé |
| `--entree DOSSIER` | images PNG ou JPEG réelles (mode `page_entiere` seulement) | jeu synthétique |

Essai rapide (environ 15 secondes avec Tesseract seul) : `--pages 4 --repetitions 2 --moteurs tesseract`.

Pour une mesure de référence à citer dans le rapport, gardez les valeurs par défaut, fermez les autres programmes, branchez la machine sur secteur et lancez deux fois : les deux séries doivent donner des médianes proches (voir `cv_repetitions_moyen`).

## 5 Lire les résultats

Trois fichiers sont écrits dans `resultats/1_4_extraction/` :

| Fichier | Contenu |
|---|---|
| `benchmark_ocr_cpu.json` | agrégats, paramètres, machine, versions, graine, empreintes du jeu, verdict O5, comparaison des moteurs |
| `benchmark_ocr_mesures.csv` | une ligne par mesure brute (moteur, mode, page, répétition, temps écoulé, temps CPU, CER) |
| `benchmark_ocr_cpu.md` | tableau de synthèse à coller dans le compte rendu Jira |

Points de lecture :

- `premier_appel_s` est le coût de démarrage à froid. Pour EasyOCR, il contient le chargement des modèles.
- `zones.ecoule_s.mediane` est le temps typique pour lire les quatre zones d'une couverture.
- `ic_bas` et `ic_haut` forment l'intervalle de Student à 95 % sur les pages ; avec peu de pages, il reste large.
- `cv_repetitions_moyen` est la variabilité entre répétitions d'une même page. Une valeur élevée (par exemple au-dessus de 0,3) signale une machine bruyante : refaire la mesure.
- `objectif_o5` donne le maximum observé, la cible de 30 s et la marge (`marge_x` fois sous la cible).
- `comparaison` donne le rapport de temps EasyOCR sur Tesseract et la p-valeur du test de Wilcoxon apparié, calculés sur les mêmes pages.

Référence existante dans le dépôt (`resultats/1_4_extraction/comparaison_moteurs.json`, 92 scans, 4 cœurs) : environ 0,44 s par page pour Tesseract contre environ 10,1 s pour EasyOCR. Votre benchmark doit retrouver le même ordre de grandeur et la même hiérarchie ; un écart d'un facteur supérieur à 2 sur ces valeurs mérite d'être expliqué (machine, nombre de fils, version).

## 6 Limites assumées

1. Le jeu est synthétique : polices propres, une seule mise en page. Les temps réels sur de vrais scans dépendent de la quantité de texte et du bruit. Le mode `--entree` permet de chronométrer des images réelles sans les versionner.
2. L'empreinte des pixels (`images_sha256`) peut changer d'une version de Pillow à l'autre, car la police intégrée change. L'empreinte des vérités textuelles (`verites_sha256`) reste identique et prouve que le contenu est le même.
3. Les temps ne se transfèrent pas d'une machine à l'autre. Citez toujours la machine, le nombre de fils et le commit.
4. Sous Windows, le temps CPU des sous-processus n'est pas mesuré : le temps écoulé fait foi.
5. Le fichier `sous_axe_1_4_extraction/extraire.py` du dépôt importe le module `resource`, propre à Linux. Sous Windows, le pipeline complet ne démarre donc pas sans WSL ou Colab ; ce benchmark, lui, fonctionne sur les deux systèmes.

## 7 Critères de réussite de la tâche

- [ ] `environnement_ocr` affiche Tesseract prêt et EasyOCR prêt sur votre machine.
- [ ] `benchmark_ocr` s'exécute sans erreur avec les valeurs par défaut et écrit les trois fichiers.
- [ ] Deux exécutions successives donnent la même empreinte `verites_sha256` et des médianes proches.
- [ ] `pytest tests/test_benchmark_ocr.py` passe.
- [ ] `ruff check .`, `mypy .` et `python -m integration_recette.controle_style .` passent.
- [ ] Le tableau `benchmark_ocr_cpu.md` est collé dans le compte rendu Jira.

## Mesure du 21 décembre 2026 (réglages par défaut)

10 pages fabriquées et dégradées, 3 répétitions, un fil, sans GPU (Intel Xeon 2,30 GHz, 2 cœurs, Tesseract 5.3.4, EasyOCR 1.7.2).

| Moteur | Mode | Médiane (s) | IC à 95 % (s) | CER moyen des zones | O5 (moins de 30 s) |
|---|---|---|---|---|---|
| Tesseract | zones | 0,463 | 0,456 à 0,482 | 0,023 | atteint |
| Tesseract | page entière | 0,341 | 0,327 à 0,349 | | atteint |
| EasyOCR | zones | 2,686 | 2,475 à 2,859 | 0,021 | atteint |
| EasyOCR | page entière | 37,936 | 36,809 à 39,463 | | non atteint |

Tesseract est environ six fois plus rapide sur les zones et cent fois plus rapide sur la page entière. Le choix de Tesseract (D9) tient donc aussi sur ce critère. Limite : d'autres calculs partageaient les deux cœurs pendant la mesure ; la variation moyenne entre répétitions est de 8 à 15 %, ce qui ne change pas l'ordre des moteurs.
