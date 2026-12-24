 # Rapport du rendu des pages de garde - Cyrielle (16/12/2026)  

# Échantillon testé
10 PDF : 3 numériques propres + 7 scannés (dont 4 à faible netteté)

## Résultats de détection
- **3/3 numériques** : page de garde détectée automatiquement avec succès (score mots-clés 6 à 8, netteté > 1400)
- **7/7 scannés** : pas de texte natif, page 1 prise par défaut (`scan_sans_texte`), à confirmer visuellement
   05_M001, 06_M002, 08_M009, 09_M003 : netteté < 50 : **images probablement illisibles ou quasi-blanches**
   02_CouverturePFE, 07_M006, 10_D001 : netteté 43 à 693 : à vérifier  


## Qualité des images
- Images numériques : netteté 1400 à 1650, luminosité 232 à 243, contraste 44 à 61 : **excellentes**
- Images scannées : netteté très variable (4 à 693) : **qualité hétérogène**, signalée dans `controle_qualite.csv`

## Alertes émises (dans controle_qualite.csv)
- `OCR_requis_page_a_confirmer` : 7 fichiers (tous les scans)
- Aucune alerte `flou` / `sombre` / `quasi_blanche` déclenchée car seuils (netteté <100, etc.) trop bas pour les scans, **à recalibrer jeudi**

## Paramètres retenus
- DPI : 300, format JPG qualité 92
- Recherche de couverture : 6 premières pages, score mots-clés
- Seuils qualité : netteté < 100, luminosité < 90 ou > 245, contraste < 30

## Blocages / points à remonter
- Les scans ont souvent une page 1 qui n’est pas la page de garde (couverture reliée, page de titre, etc.) : prévoir une vérification manuelle ou une détection basée sur YOLO (sous-axe 1.3) pour les scans
- Les faibles nettetés (< 50) sur 4 scans suggèrent des scans dégradés ou des pages blanches : à traiter avec 1.4 (OCR) et 1.1 (re-scan si possible)
## Livrables
- `render_cover.py` : script de rendu et contrôle qualité
- `controle_qualite.csv` : tableau des 10 résultats
- 10 images JPG dans `pilote_10_images/` (espace privé contenu dans le drive)