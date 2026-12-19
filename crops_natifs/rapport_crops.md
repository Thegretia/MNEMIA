# Test des crops sur champs natifs synthetiques

| cas du detecteur | ok | tronque | trop_large | vide | faux | zone_non_detectee | boite_invalide |
|---|---|---|---|---|---|---|---|
| parfait | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| decale_leger | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| trop_serre | 1 | 4 | 0 | 4 | 0 | 0 | 3 |
| trop_large | 10 | 0 | 2 | 0 | 0 | 0 | 0 |
| non_detectee | 1 | 0 | 0 | 0 | 0 | 11 | 0 |

Lecture : 'ok' = texte du crop identique au champ attendu.
Limite : PDF fabriques par script ; les boites sont simulees, pas celles du vrai detecteur.