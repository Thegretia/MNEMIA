# Fiche du modèle pixels_lr, version v0.5.0

## 1 Identité

Fichier `pixels_lr.joblib`, SHA-256 `7766fd791638abebecd85a7042c0452a38fa3e8295ba1c3bd4693efa88b8b266`.

Régression logistique scikit-learn 1.10.0, licence BSD-3-Clause.

## 2 Usage prévu

Branche de secours : décide seule quand le document n'a pas de texte exploitable.

Hors usage : tout autre type de document que les mémoires et rapports du département.

## 3 Données d'entraînement

Corpus synthétique uniquement (générateur ReportLab, scans simulés), aucun document réel. Développement : 490 documents, validation croisée stratifiée groupée en 5 plis, 3 graines. Test scellé de 82 documents jamais utilisé pour l'entraînement ni le réglage.

## 4 Performances

AUC en validation croisée : 0,856 (IC à 95 % 0,840 à 0,872, n = 15).

Précision moyenne en validation croisée : 0,858 (IC à 95 % 0,834 à 0,882, n = 15).

AUC sur le découpage par année : 0,810 (IC à 95 % 0,810 à 0,810, n = 3).

Temps d'inférence par document : 0,23 ms (IC à 95 % 0,19 à 0,28 ms, n = 15).

Seuil image seule : 0,0821 ; rappel 0,903, précision 0,644 (113 faux positifs, 22 faux négatifs sur 490 documents).

## 5 Limites

Précision faible : utilisée seule, la branche image laisse passer beaucoup de documents qui ne sont pas des mémoires.

Les vrais mémoires sont évalués à part (protocole_donnees_reelles.md).

## 6 Sécurité

Fichier joblib (pickle) : l'empreinte est vérifiée contre le registre avant tout chargement.
