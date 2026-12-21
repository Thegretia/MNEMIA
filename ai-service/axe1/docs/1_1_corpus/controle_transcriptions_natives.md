# Contrôle des transcriptions natives des vrais mémoires

Tâche J2 de FOUODJI TAKO Prudencia (PR #67). Rapport complet : `rapport_controle_transcriptions_natives.pdf`. Code : `donnees_reelles/creer_depot.py` (dossier privé sans doublons) et `donnees_reelles/controle_natifs.py` (contrôle). Tests : `tests/test_controle_natifs.py` (7).

## Mesures sur les vrais mémoires (19 décembre 2026)

162 PDF natifs analysés automatiquement, 30 ouverts à la main. Aucun nom ni titre n'est cité.

| Constat à la main, 30 PDF | PDF |
|---|---|
| aucune perte | 13 |
| PDF d'une seule page (couverture sans corps ni résumé) | 8 |
| couverture absente (dédicace ou page blanche en tête) | 9 |
| texte illisible, mots coupés, mots utiles au GRU perdus | 0 |

Conclusion : l'extraction native ne perd rien ; les défauts viennent des fichiers. Un mémoire sur trois environ de cet échantillon n'a pas de couverture en page 1, ce que D14 et D15 traitent à l'inventaire. Les 30 PDF ne sont pas un échantillon représentatif : 10 ont été choisis parmi les alertes.

## Entrées et sorties

| Étape | Entrée | Sortie |
|---|---|---|
| `creer_depot` | dossier collecté, `typologie_v2.csv` de `analyse_texte_natif.py` | dossier privé : `01_PDF_natifs/MNM-4XXXXX.pdf`…, `index.csv`, `registre_identifiants.json`, `correspondance_privee.csv` |
| `controle_natifs` | `<prive>/01_PDF_natifs` | `<prive>/controle_texte` : indicateurs par PDF, échantillon à contrôler, `resume_natifs.json` (effectifs, publiable) |

```bash
cd ai-service/axe1
python -m donnees_reelles.creer_depot --source <collecte> --typologie <typologie_v2.csv> --prive <dossier privé>
python -m donnees_reelles.controle_natifs --prive <dossier privé> --publier
```

## Intégration du 21 décembre 2026

Les recommandations du rapport sont appliquées : alerte `peu_de_pages` (moins de 3 pages), qui aurait signalé les 8 PDF d'une page passés inaperçus ; police dite mal décodée seulement au-delà de 2 % de caractères illisibles, puces de mise en forme exclues (les 4 alertes ouvertes étaient fausses). Les identifiants `MEM-` deviennent `MNM-4XXXXX`, attribués par le registre privé de la chaîne. Les deux scripts refusent un dossier privé situé dans le dépôt. Les effectifs du rapport datent d'avant ces changements : le contrôle est à relancer sur les 162 PDF par la détentrice des données.
