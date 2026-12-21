# Dictionnaire d'étiquettes — corpus mémoires (sous-axe 1.1)

Responsable : TSAGUE TIP Nydhelle Audrey Chloé
Version : v1 — 16/12/2026

## 1. Colonnes ajoutées au `manifest.csv`

| Colonne | Valeurs autorisées | Règle |
|---|---|---|
| `source_kind` | `real` \| `synthetic` | Toujours renseignée. Aucun mélange silencieux. |
| `document_type` | `memoire` \| `autre` \| `incertain` | Voir règles section 2. |
| `autorise` | `oui` \| `non` | `oui` seulement si l'accord écrit couvre le document. |
| `source` | `archives_departement` \| `secretariat` \| `genere` \| `modele_public` | Origine du fichier. |
| `annee` | entier à 4 chiffres ou vide | Année de soutenance, vide si illisible. Ne jamais deviner. |
| `motif_incertain` | texte libre | Obligatoire si `document_type = incertain`. |
| `annotateur` | initiales | Qui a étiqueté. |
| `date_etiquetage` | AAAA-MM-JJ | Traçabilité. |

## 2. Règles de décision `document_type`

**memoire** : page de garde d'un mémoire soutenu (ou de fin d'études). Elle porte au moins deux de ces éléments : titre du travail, nom de l'auteur, encadrant(s) ou directeur, année, mention du diplôme ou de l'établissement.

**autre** : tout document qui n'est pas une page de garde de mémoire : facture, article, sommaire, page de contenu, résumé seul, bibliographie, lettre, formulaire.

**incertain** : le signal est incomplet. Exemples : page de garde de rapport de stage ou de projet (cas à trancher en équipe, puis noter la règle ici), page abîmée, page coupée. Un document incertain n'est jamais forcé en `memoire`. Le motif est écrit.

> Décision d'équipe à prendre : un rapport de stage ou de projet est-il `memoire` ou `autre` ?
> Règle retenue : _à compléter après accord du groupe_.

## 3. Règles d'autorisation

- Sans accord écrit, `autorise = non` et le document reste hors corpus.
- Un document `autorise = non` n'est ni annoté, ni splitté, ni envoyé sur Colab.
- Les documents synthétiques ont `autorise = oui` et `source = genere`.
- Le traitement sur Colab / Drive de documents réels n'est fait que si l'accord couvre aussi le traitement cloud.

## 4. Règles de provenance

- `real` : document issu des archives ou du secrétariat.
- `synthetic` : généré par le groupe, avec de faux noms. Doit être déclaré comme tel dans le rapport.
- Un exemple présenté en démonstration indique toujours sa provenance.

## 5. Transcriptions de référence

- On recopie le texte exact de chaque zone : `theme`, `auteurs`, `encadrants`, `annee`.
- Pas de correction orthographique, pas de reformulation, accents conservés.
- Plusieurs personnes : une par ligne.
- Zone absente : vide. Zone illisible : vide et marquée `ambigu` avec une note.
- Aucune inférence : si on ne lit pas, on n'écrit pas.

## 6. Données privées

Aucun PDF réel, aucune page de garde et aucun nom réel dans le dépôt GitHub. Le dépôt ne contient que du code, des schémas et des exemples synthétiques.
