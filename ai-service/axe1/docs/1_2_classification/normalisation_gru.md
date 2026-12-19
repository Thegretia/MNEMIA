# Normalisation du texte pour la branche GRU

Axe 1 · Sous-axe 1.2 (J2, 17/12/2026) · Responsable : DONGTSAGUE AYMLE Miguel
Branche de travail : `miguel-ocr-metadonnees`

## Objectif

Définir un nettoyage lexical **conservateur** du texte des transcriptions,
sans effacer les mots discriminants (mémoire / autre). Le tokenizer et le GRU
(KPOUMIE) utilisent la fonction `nettoyer_texte_gru`.

## Fichiers

- `normalisation_gru.py` : fonction de nettoyage + contrôle anti-perte de mots.
- `test_normalisation_gru.py` : 13 tests unitaires (exemples synthétiques).

## Règles

1. Unicode NFC (accents composés).
2. Ligatures (ﬁ, ﬂ, ﬀ, ﬃ, ﬄ) développées ; apostrophes et guillemets
   typographiques uniformisés. `œ` et `æ` conservés.
3. Caractères invisibles supprimés (soft hyphen, zero-width) ; caractères de
   contrôle remplacés par une espace.
4. Espaces et sauts de ligne multiples réduits à une seule espace.
5. Minuscules. Accents, ponctuation et chiffres conservés.
6. Texte vide ou absent : chaîne vide (le document n'est pas rejeté).

Non fait volontairement : correction de mots, suppression de mots vides,
lemmatisation, remplacement des chiffres, recollage des mots coupés en fin de
ligne. La même fonction sert à l'entraînement, à la validation et à l'inférence.

## Place dans la chaîne

Depuis le 18/12, la fonction est branchée : `modeles.normaliser_texte` appelle `nettoyer_texte_gru`
avant sa propre mise en forme (minuscules, ponctuation retirée). Elle s'applique donc partout où la
branche texte lit un texte : entraînement (`experiences.py`, `entrainer_gru.py`, `entrainer_final.py`)
et inférence (`inference_classification.py`, `integration_recette/pipeline.py`).

| | Valeur |
|---|---|
| Entrée | texte brut d'un document : texte natif ou OCR des deux premières pages (`donnees.texte_document`) |
| Sortie | texte nettoyé (chaîne de caractères) ; texte vide ou absent -> chaîne vide |
| Appelée par | `sous_axe_1_2_classification.modeles.normaliser_texte` |
| Identifiants | ceux de la chaîne (`MNM-XXXXXX`) dans le contrôle ci-dessous |

## Utilisation

```python
from sous_axe_1_2_classification.normalisation_gru import nettoyer_texte_gru
texte_propre = nettoyer_texte_gru(texte_brut)
```

Contrôle anti-perte sur les textes d'entraînement de la chaîne (plis 1 à 4 de `decoupage.json`,
texte du cache `textes_classification.json`), depuis `ai-service/axe1` :

```bash
python -m sous_axe_1_2_classification.normalisation_gru --corpus \
    resultats/1_2_classification/controle_normalisation_gru.json
```

Un fichier au format `[{"doc_id": "MNM-XXXXXX", "texte": "...", "label": "memoire|autre"}]` reste accepté
à la place de `--corpus`.

Tests : `python -m pytest tests/test_normalisation_gru.py -q`

## État de validation

- Tests unitaires : 13, verts.
- Contrôle sur les 392 textes d'entraînement du corpus synthétique (18/12) : aucun des 30 mots les plus
  fréquents de chaque classe ne disparaît après nettoyage (`mots_perdus` vide pour `memoire` et `autre`).
  Résultat : `resultats/1_2_classification/controle_normalisation_gru.json`.
- Robustesse (MATOUKAM, `docs/1_2_classification/robustesse_texte.md`) : la ligature et le trait d'union
  conditionnel, qui cassaient des mots avant le branchement, sont corrigés.

## Contraintes du plan

- Données synthétiques uniquement : aucun mémoire réel, aucune donnée personnelle.
- Le **test scellé n'est jamais utilisé**.
