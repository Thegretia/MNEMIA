# Audit des images d'entrée du classifieur

Tâche J2 (17/12/2026) de KWARISSA LADA Lydia, reprise le 18/12/2026. Outil : `sous_axe_1_1_corpus/controles/audit_images.py`, tests : `tests/test_audit_images.py` (6). Résultats : `resultats/1_1_corpus/audit_images_entree.csv` (une ligne par document, mesures et anomalies) et `audit_images_entree.json` (synthèse).

## Commande

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
python -m sous_axe_1_1_corpus.controles.audit_images
```

## Règles

L'outil mesure la couverture (page 1) de chacun des 490 documents du développement.

| Anomalie | Règle |
|---|---|
| Page quasi vide | moins de 0,3 % de pixels d'encre (niveau < 128) |
| Mal cadrée | encre à moins de 1 % d'un bord |
| Inclinée | angle estimé > 2° |
| Inclinaison non mesurable | angle estimé à la borne de recherche (± 3°) : l'estimateur a échoué |
| Format | rapport hauteur/largeur à plus de 3 % de l'A4 |
| Résolution faible | plus petit côté < 1 000 pixels |
| Atypique dans le lot | netteté ou contraste trop faibles, luminosité ou part d'encre trop basses ou trop hautes : écart à la médiane de plus de 3,5 écarts absolus médians, calculé séparément pour les numériques et les scans |

Une netteté ou un contraste élevés ne gênent ni l'OCR ni le classifieur : ils ne sont pas signalés.

## Résultat du 18/12 (corpus régénéré)

**483 couvertures sur 490 sans anomalie.** Aucune page vide, mal cadrée, hors format ou en résolution faible. Les numériques sont homogènes (netteté médiane 802, contraste 32, luminosité 250). Les scans sont plus dispersés (netteté de 41 à 1 408, médiane 341 ; luminosité de 197 à 251), sans valeur atypique au sens de la règle.

Les 7 anomalies sont toutes des scans dont **l'inclinaison n'a pas pu être mesurée** : MNM-000044, MNM-000102 (autre), MNM-000123, MNM-000188, MNM-000423, MNM-000531, MNM-000572 (mémoire). Comparé à l'angle réellement appliqué par le générateur de scans (entre −2° et +2°), l'estimateur `commun.pretraitement_image.estimer_inclinaison` est très précis sur les 196 autres scans : erreur médiane de 0,06°, avec un signe opposé, puisqu'il renvoie l'angle de correction. Sur ces 7 pages, en revanche, il s'arrête à la borne de ± 3°, avec jusqu'à 4° d'erreur. Le prétraitement OCR retenu (`fond`) ne redresse pas les pages, donc ces erreurs ne touchent pas la chaîne livrée. Elles toucheraient en revanche une variante « redressement » : il faut corriger l'estimateur avant de l'utiliser (piste : restreindre la projection aux blocs de texte longs).

## Ce que la netteté ne dit pas

Sur les 203 scans, le rang de la netteté n'est pas corrélé à l'erreur de caractères de Tesseract sur la même page (corrélation de rangs −0,05, CER de `cer_scans_developpement.csv`, prétraitement `fond`). Il en va de même pour le contraste, la luminosité et les paramètres de dégradation du générateur (flou, bruit, JPEG, ombre), tous entre −0,12 et +0,08. Les dégradations simulées sont donc trop douces pour gêner l'OCR, et un seuil de flou ne doit pas servir à écarter des pages : c'est la confiance OCR mesurée qui décide (voir `lot_scanne_lisible.md`). L'ancien seuil « netteté < 100 = flou » du contrôle de préparation OCR aurait écarté 14 scans dont le CER moyen (1,9 %) est plus bas que celui des autres (2,4 %).
