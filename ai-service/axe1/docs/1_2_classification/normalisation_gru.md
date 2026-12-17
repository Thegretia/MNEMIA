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

## Utilisation

```python
from normalisation_gru import nettoyer_texte_gru
texte_propre = nettoyer_texte_gru(texte_brut)
```

Tests : `python -m unittest -v`

Contrôle sur les vraies données (une fois reçues) :
`python normalisation_gru.py transcriptions_train.json`

## État de validation

- Tests unitaires : OK sur exemples fabriqués à la main.
- **À faire** : valider sur les vraies transcriptions du train (voir ci-dessous).

## Dépendances (à compléter par le superviseur)

| Besoin | Responsable (plan J1) | Où le trouver |
|---|---|---|
| Échantillon d'environ 30 transcriptions du **train**, avec doc_id et schéma | KPOUMIE Amza, KONO TCHOUMBA Jordan | branche à indiquer |
| Textes natifs (PDF numériques) | FOUODJI TAKO Prudencia | branche à indiquer |
| Transcriptions de scans synthétiques (textes bruités) | LINAMOU Guy | branche à indiquer |
| Labels mémoire/autre | TSAGUE TIP Nydhelle | branche à indiquer |
| Confirmation que les règles conviennent au tokenizer et à la longueur de séquence | KPOUMIE Amza (J2) | à confirmer |

Hypothèse à confirmer avec KPOUMIE : format d'entrée du contrôle
`[{"doc_id": "...", "texte": "...", "label": "memoire|autre"}]`.

## Contraintes du plan

- Données synthétiques uniquement : aucun mémoire réel, aucune donnée personnelle.
- Le **test scellé n'est jamais utilisé** (ouverture réservée au 20/12).
