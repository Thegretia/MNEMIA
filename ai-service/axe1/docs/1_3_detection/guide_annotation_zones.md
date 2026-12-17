# Guide d'annotation des zones bibliographiques

Pour : toute la classe (annotation participative, environ 6 pages chacun) · Coordination : sous-axe 1.1 · Utilisateurs : 1.3 (détection), 1.4 (OCR en mode oracle)
Référence : cahier des charges v5.0, §6.6. En cas de doute, la règle de ce guide l'emporte sur l'intuition, et on note le cas dans la section « Cas tranchés ».

## 1. Ce qu'on annote

Seulement les **pages de garde de mémoires** (`type_reel = memoire`). Les documents « autre » ne reçoivent aucune boîte.
L'image annotée est la page **rendue à 200 dpi** (1654 × 2339 px pour un A4), ou la photographie **après redressement**. Ne jamais annoter une miniature : les coordonnées seraient fausses.

## 2. Les quatre classes

| Classe | La boîte englobe | La boîte n'englobe pas |
|---|---|---|
| `titre` | Toutes les lignes du titre ou du thème, sous-titre compris | Le libellé « Thème : », « Sujet : », « Mémoire présenté en vue de… » |
| `auteurs` | Le bloc des noms d'étudiants (tous les noms, matricules compris s'ils sont sur les mêmes lignes) | « Présenté par », « Rédigé par », « Par : » |
| `encadrants` | Le bloc des encadrants et directeurs, académiques et professionnels, **titres inclus** (Dr, Pr, Ing.) | « Sous la direction de », « Encadreur : », les membres du jury |
| `annee` | Le groupe de chiffres de l'année académique ou de soutenance (« 2018-2019 », « 2019 ») | « Année académique », « Soutenu le », le jour et le mois |

## 3. Règles de tracé

1. **Boîte serrée** : 5 pixels de marge au plus autour de l'encre.
2. **Une seule boîte par classe et par page.** Si les encadrants sont en deux blocs séparés (académique à gauche, professionnel à droite), on trace **une** boîte qui englobe les deux.
3. **Classe absente = aucune boîte.** Jamais de boîte vide ou « devinée ».
4. Une zone coupée par le bord de la photo : on annote la partie visible.
5. Texte manuscrit ou tampon par-dessus : on annote quand même si le texte est lisible.
6. Logos, armoiries, en-têtes ministériels : jamais annotés.

## 4. Valeurs normalisées (champ `valeurs` d'annotations.json)

- `titre` : une ligne, en majuscules, accents conservés.
- `auteurs` : une chaîne par personne, forme « NOM Prénom ».
- `encadrants` : une chaîne par personne, titre conservé (« Dr NOM Prénom »).
- `annee` : quatre chiffres ; pour « 2018-2019 », on retient **2019** (année de soutenance).

## 5. Outil : Label Studio (Apache-2.0)

```bash
pip install label-studio
label-studio start            # http://localhost:8080, en local : les pages réelles ne quittent pas la machine (niveau N2)
```

Projet → *Labeling Setup* → *Custom template*, coller :

```xml
<View>
  <Image name="image" value="$image" zoom="true" zoomControl="true"/>
  <RectangleLabels name="zone" toName="image" strokeWidth="2">
    <Label value="titre" background="#E4572E"/>
    <Label value="auteurs" background="#29335C"/>
    <Label value="encadrants" background="#F3A712"/>
    <Label value="annee" background="#669BBC"/>
  </RectangleLabels>
  <TextArea name="texte" toName="image" perRegion="true" editable="true" placeholder="Transcription brute de la zone"/>
</View>
```

Export : *Export → JSON* puis le script d'export du sous-axe 1.1 produit `annotations.json`. Ne pas exporter directement au format YOLO : le contrat commun est `annotations.json`, la conversion YOLO est faite par `sous_axe_1_3_detection/yolo/contract_to_yolo.py`.

Raccourcis utiles : touches 1 à 4 pour choisir la classe, `Ctrl+Entrée` pour valider.

## 6. Contrôle de qualité

- 20 pages sont annotées deux fois par deux personnes différentes.
- Accord attendu : **IoU moyen ≥ 0,80 par classe** et **taux d'erreur de caractères < 3 %** entre transcriptions.
- Résultats dans `annotations/verification_20_pages.json`. Si une classe est sous 0,80, on relit ce guide ensemble et on corrige les pages concernées.

## 7. Cas tranchés

| Date | Cas | Décision |
|---|---|---|
| | | |
