# Couvertures synthétiques normalisées (Axe 1 · 1.1)

Responsable : NOU MEDEM Nerge · Script : `ai-service/axe1/sous_axe_1_1_corpus/generateurs/couvertures_synthetiques.py` · Tests : `ai-service/axe1/tests/test_couvertures_synthetiques.py`

## Ce que c'est
Fausses pages de garde de mémoire. Noms, thèmes, établissements, logos, matricules et téléphones sont **inventés**.
Aucune donnée réelle, aucune image réelle. `source_kind = synthetic` dans `index.csv` et dans chaque JSON.

## Deux gabarits (`--style`)
- `classique` : en-tête université, mention du diplôme, thème, auteurs, encadrants, année (6 établissements fictifs).
- `enspd` : mise en page inspirée des couvertures d'écoles d'ingénieurs : double cadre bleu, en-tête bilingue sur deux colonnes
  avec deux logos, mention du diplôme (encadrée ou non), Filière/Axe, « THÈME : » (parfois dans un bandeau bleu),
  « Effectué du … à … », « Par : » + nom (+ matricule), encadrants sur une ou deux colonnes avec fonction, bandeau « Année académique ».
- `mixte` (défaut) : environ 50 % de chaque, tirage reproductible avec la graine.

## Normalisation
- PNG, RGB, portrait, 1240 x 1754 px (A4 ~150 dpi), pour toutes les pages.
- 4 classes YOLO : 0 THEME, 1 AUTEURS, 2 ENCADRANTS, 3 ANNEE.
- Boîtes = valeur seule (noms), sans « Présenté par / Par / Sous la direction de » (`--box-mode value`, défaut).
  `--box-mode label` inclut l'étiquette. À confirmer avec le guide de zones de Kono Tchoumba.
- ENCADRANTS : une seule boîte englobe les deux colonnes (noms + fonctions). Matricule et option sont hors boîte.
- ANNEE : le texte complet « Année académique : 2025-2026 ».
- Identifiants (depuis le 18/12) : ceux de la chaîne, par lot (`--lot`, défaut 10) : `MNM-210001`, `MNM-210002`… ;
  les documents « autre » provisoires (`autres_provisoires.py`) sont au lot 11 (`MNM-211001`…) ; les 6 couvertures
  d'exemple du dépôt sont au lot 0 (`MNM-200001` à `MNM-200006`). Voir `identifiants_chaine.md`.

## Commandes
```
pip install pillow pytest
python ai-service/axe1/sous_axe_1_1_corpus/generateurs/couvertures_synthetiques.py --n 60 --seed 42 --out ../data_synthetique
python ai-service/axe1/sous_axe_1_1_corpus/generateurs/couvertures_synthetiques.py --check ../data_synthetique
cd ai-service/axe1 && python -m pytest tests/test_couvertures_synthetiques.py
```

## Sorties
`images/`, `labels/` (YOLO), `fields/` (texte + boîtes en pixels + style), `index.csv`.

## Limites
- Pages propres et à plat, sans photo ni bruit de scan (rôle de Djontu et de Linamou).
- Classe « mémoire » uniquement ; les « autre » sont produits par Tsague Tip.
- Diversité encore limitée (9 établissements fictifs, thèmes combinés) : risque que le modèle apprenne les gabarits.
