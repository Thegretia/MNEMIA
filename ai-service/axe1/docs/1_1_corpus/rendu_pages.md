# Rendu des pages synthétiques en images (sous-axe 1.1)

Auteure : MENEHENOUE Cyrielle Gladys · Branche : `cyrielle-rendu-couverture` · 

## À quoi ça sert
Transforme les PDF synthétiques (scans simulés) en images de pages, **rattachées aux `document_id`**
du manifeste, et contrôle leurs dimensions et leur orientation. Les images servent ensuite à la
classification (1.2), à l'annotation et à la détection (1.3) et à l'OCR (1.4).

## Format d'identifiant (celui de la chaîne, depuis le 18/12)
L'identifiant `MNM-XXXXXX` est lu dans le nom du PDF (`MNM-702001.pdf`, scan simulé du lot60b).
Les images sont nommées comme les pages de la chaîne : `<doc_id>_p1.png`, `_p2.png`…
Un PDF dont le nom ne porte pas d'identifiant n'est pas rendu et reçoit l'alerte `doc_id_hors_contrat` ;
les anciens noms (`SYN-MEM-0001_SCAN.pdf`) se convertissent avec `annotation/renommer_vers_doc_id.py --lot lot60b`.
L'ancien `pages_index.csv` du lot60b (`resultats/1_1_corpus/pages_index.csv`) a été converti au nouveau format.

## Installation
```bash
python -m venv .venv
.venv\Scripts\activate        
pip install -r requirements.txt
```

## Utilisation
```bash
python sous_axe_1_1_corpus/generateurs/rendu_pages.py --src <dossier_des_PDF> --out <dossier_des_images> \
       --manifest <manifest.csv> --ref <dossier_des_images_sources>
```
- `--src` : dossier contenant les PDF (obligatoire)
- `--out` : dossier de sortie des images et de `pages_index.csv` (obligatoire)
- `--manifest` : `documents.json` ou CSV à colonne `doc_id` (optionnel, active le contrôle de rattachement)
- `--ref` : couvertures sources `<doc_id>.png` pour tester l'orientation (optionnel ; pour un scan simulé,
  la couverture de sa source, identifiant - 500000)
- `--dpi` : résolution de rendu, 150 par défaut (A4 rendu en 1240 × 1754 px)

## Sortie : `pages_index.csv`
| Colonne | Contenu |
|---|---|
| `doc_id` | identifiant de la chaîne (`MNM-…`) |
| `fichier` | nom du PDF rendu |
| `page`, `image` | numéro de page et nom du fichier image |
| `largeur_px`, `hauteur_px`, `orientation` | dimensions et orientation (portrait/paysage) |
| `alertes` | `ok` ou liste séparée par `;` |

Alertes possibles : `document_id_absent_du_manifeste`, `paysage`, `dimensions_LxH_attendu_1240x1754`,
`rotation_pdf_N`, `page_tournee_180`, `image_source_absente`, `ERREUR: …` (fichier illisible, le lot continue).

## Tests
```bash
python -m pytest tests/test_rendu_pages.py
```
4 tests : page normale, page paysage, `document_id` absent du manifeste, fichier illisible isolé.

## Résultat mesuré (lot60b de Djontu)
60 PDF rendus en 60 images, toutes 1240 × 1754 px en portrait, **0 alerte**, manifeste régénéré avec
`inventaire.py` et vérifié sans erreur (60 lignes).

## Règles de données
- Les images (≈ 142 Mo pour 60 pages) ne sont **pas** poussées sur GitHub : stockage privé (Drive).

## Limites
- Le contrôle d'orientation détecte 0° ou 180° par comparaison à l'image source ; il ne détecte pas
  une rotation de 90° sur une page déjà au format A4 portrait (celle-ci serait signalée par ses dimensions).
- Testé sur des scans synthétiques peu dégradés ; à revalider sur des scans plus abîmés.
