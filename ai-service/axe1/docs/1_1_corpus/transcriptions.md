# Schéma des transcriptions et textes synthétiques

Tâche J1 du sous-axe 1.1 confiée à KPOUMIE Amza : définir le schéma des transcriptions et générer des textes synthétiques reliés aux `doc_id`. Code : `sous_axe_1_1_corpus/transcriptions.py` ; contrat : schéma `transcriptions` de `commun/contrats.py`, exporté dans `contrats/transcriptions.schema.json` ; tests : `tests/test_transcriptions.py`.

## Usage
Les textes servent de vérité de référence pour l'OCR (1.4) et le texte de la classification (1.2) : ce qui est écrit sur chaque page, et les champs attendus.

```
python -m sous_axe_1_1_corpus.transcriptions generer --documents documents.json --sortie transcriptions.json
python -m sous_axe_1_1_corpus.transcriptions verifier --transcriptions transcriptions.json --documents documents.json
```

Sans `documents.json`, `--doc-ids MNM-000001 MNM-000002 …` génère des mémoires pour une liste d'identifiants.

## Schéma (version de contrat 1.0)
```
{
  "version_contrat": "1.0",
  "corpus": "mnemia_synthetique",
  "synthetique": true,
  "generateur": {"nom": "sous_axe_1_1_corpus.transcriptions", "graine": 20261216},
  "transcriptions": [
    {
      "doc_id": "MNM-000001",
      "label": "memoire",
      "source": "synthetique",
      "langue": "fr",
      "champs": {"theme": "…", "auteurs": ["…"], "encadrants": ["…"], "annee": "2017", "resume": "…"},
      "pages": [{"page": 1, "texte": "…couverture…"}, {"page": 2, "texte": "Résumé…"}],
      "sha256_texte": "…64 caractères hexadécimaux…"
    }
  ]
}
```

- `doc_id` suit le contrat (`MNM-` et six chiffres) ; `synthetique` vaut toujours `true` : le schéma refuse un fichier de vrais mémoires.
- `champs` a la même forme que la vérité terrain des annotations (`_CHAMPS_VERITE`).
- `source` : `synthetique` ici ; `manuelle` et `ocr` sont prévus pour des transcriptions saisies ou relues.
- `sha256_texte` : SHA-256 des textes des pages joints par `\n\f\n`, pour détecter une modification.

## Garanties
- Le texte d'un document ne dépend que de son `doc_id` et de la graine : l'ordre de génération ne change rien, une régénération donne le même fichier.
- Noms fabriqués par `contenu.nom_fictif`, établissement fictif : aucune donnée réelle.
- `verifier` contrôle le schéma, l'unicité des `doc_id`, la liaison avec `documents.json` (aucun document sans transcription, aucune transcription orpheline), la numérotation des pages, l'empreinte, et la présence de chaque champ sur la couverture (thème, année, chaque auteur et encadrant) et du résumé dans les pages.

Contrôle : 50 transcriptions générées pour `MNM-000001` à `MNM-000050`, 0 erreur à la vérification, fichier identique à l'octet près en ordre inverse.
