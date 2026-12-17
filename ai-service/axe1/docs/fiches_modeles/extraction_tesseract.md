# Fiche de l'extraction par Tesseract, version v0.5.0

## 1 Identité

Tesseract 5.3.4, modèle fra, LSTM (--oem 1), --psm 6. Licence Apache-2.0. Prétraitement « fond », marge 0,005.

## 2 Usage prévu

Lire les zones détectées sur les scans ; les PDF numériques passent par la couche texte.

## 3 Performances

Sur 92 mémoires scannés, boîtes vraies : CER 0,0087 (IC à 95 % 0,0010 à 0,0164, n = 92) ; champs exacts 0,928 sur 460.

De bout en bout avec le détecteur retenu : 0,951 de champs exacts sur 225 (IC 0,916 à 0,982).

Temps CPU d'OCR par page : 0,44 s (IC à 95 % 0,41 à 0,47 s, n = 92).

## 4 Limites

La petite zone ANNEE est la plus fragile sur les scans (journal, J3).
