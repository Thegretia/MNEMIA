# Typologie, doublons et lisibilité du corpus

Tâche J1 du sous-axe 1.1 confiée à KWARISSA LADA Lydia : classer les PDF en numériques ou scannés, détecter les doublons, vérifier la lisibilité, produire le tableau de typologie et la liste des anomalies. Code : `sous_axe_1_1_corpus/manifeste/typologie.py`, tests : `tests/test_typologie.py`.

## Commande
Après l'inventaire (`docs/1_1_corpus/regles_identifiants.md`), depuis `ai-service/axe1` :

```
python -m sous_axe_1_1_corpus.manifeste.typologie --entree <dossier> --manifeste <privé>/manifest.csv \
    --sortie <privé> --bilan <privé>/bilan_typologie.json
```

`typologie.csv` et `anomalies.csv` contiennent les chemins, donc parfois des noms de personnes : ils restent dans le dossier privé. Le bilan ne contient que des effectifs.

## Règles
Jusqu'à 20 pages par document, réparties du début à la fin, sont examinées.

| Page | Condition |
|---|---|
| scan | les images couvrent au moins la moitié de la page et la page porte moins de 200 caractères |
| scan_ocr | même couverture, 200 caractères ou plus (scan déjà passé à l'OCR) |
| texte | images sur moins de la moitié de la page, au moins 20 caractères |
| vide | ni l'un ni l'autre |

| Document | Condition |
|---|---|
| scanne | au moins 90 % des pages non vides sont des scans |
| numerique | au plus 10 % |
| mixte | entre les deux (signalé `type_mixte`) |
| image | fichier JPG ou PNG (page photographiée ou scannée) |
| non_analysable | vide, corrompu, protégé, Word, archive |

Lisibilité, pour les scans et les images : résolution d'au moins 150 dpi, netteté (variance du laplacien à 100 dpi) d'au moins 100, contraste (écart type des gris) d'au moins 30. Un critère manqué donne `a_verifier` avec son motif.

Doublons :
- `doublon_exact` : même SHA-256, donc même `document_id` ;
- `quasi_doublon` : textes du corps (pages 3 et suivantes) à 5 % près en distance Indel, nombre de pages à 10 % près ; ou même image de première page (dHash 16 x 16, au plus 8 % de bits différents) à nombre de pages égal.

Autres anomalies relevées : `page_unique` (PDF d'une page, en général une couverture déposée à part, à rattacher à son mémoire), `nom_incoherent` (fichier nommé « couverture » ou « page de garde » qui compte plus de 3 pages), plus celles de l'inventaire (`fichier_vide`, `pdf_corrompu`, `format_non_pdf`, `archive`…).

## Pourquoi pas la première page seule
`integration_recette.pipeline.detecter_type` décide sur les caractères de la page 1. Sur l'échantillon du Drive du 18/12 (19 fichiers téléchargés, 16 PDF analysables), cette règle diverge de la typologie sur 4 PDF sur 16 :
- deux couvertures Word posées sur une image pleine page (57 caractères, image sur 91 % de la page) passent pour numériques alors que leur texte est dans l'image ;
- deux copies d'un mémoire numérique dont la page 1 est blanche passent pour des scans.
La typologie les classe correctement. La version figée v0.5.0 n'est pas modifiée ici ; la correction de `detecter_type` est à proposer par la boucle contrôlée.

## Contrôle sur l'échantillon réel (18/12)
19 fichiers de 8 dossiers du Drive, choisis pour couvrir les cas connus (fichier vide, Word, image JPG, scans iPhone et iText, couvertures isolées, copies entre dossiers). Résultat : 19 fichiers typés sur 19, 4 paires de copies exactes retrouvées dont une sous un nom de couverture, 1 scan à 120 dpi signalé, 16 PDF sur 16 classés comme le montrent leurs indicateurs bruts relus un par un (caractères et part d'image par page). Le corpus complet du Drive (plus de 400 fichiers) reste à passer, voir `docs/1_1_corpus/decoupage_reel.md`.
