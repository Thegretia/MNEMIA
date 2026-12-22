# Fiche du modèle tfidf_lr, version v0.5.0

## 1 Identité

Fichier `tfidf_lr.joblib`, SHA-256 `7e6764234f2380556008971edcbe74f0ce1769325d1f15999751e9943fd1d9c5`.

Régression logistique scikit-learn 1.10.0, licence BSD-3-Clause.

## 2 Usage prévu

Branche principale : décide seule dès que le document porte au moins 20 caractères de texte (poids de l'image 0 après fusion).

Hors usage : tout autre type de document que les mémoires et rapports du département.

## 3 Données d'entraînement

Corpus synthétique uniquement (générateur ReportLab, scans simulés), aucun document réel. Développement : 490 documents, validation croisée stratifiée groupée en 5 plis, 3 graines. Test scellé de 82 documents jamais utilisé pour l'entraînement ni le réglage.

## 4 Performances

AUC en validation croisée : 1,000 (IC à 95 % 1,000 à 1,000, n = 15).

Précision moyenne en validation croisée : 1,000 (IC à 95 % 1,000 à 1,000, n = 15).

AUC sur le découpage par année : 1,000 (IC à 95 % 1,000 à 1,000, n = 3).

Temps d'inférence par document : 0,14 ms (IC à 95 % 0,13 à 0,16 ms, n = 15).

Seuil réglé hors pli : 0,5095 ; rappel 1,000 et précision 1,000 sur 490 documents.

## 5 Limites

Le score parfait tient au vocabulaire du générateur synthétique : il ne prédit pas le score sur de vrais mémoires.

Les vrais mémoires sont évalués à part (protocole_donnees_reelles.md).

## 6 Sécurité

Fichier joblib (pickle) : l'empreinte est vérifiée contre le registre avant tout chargement.
