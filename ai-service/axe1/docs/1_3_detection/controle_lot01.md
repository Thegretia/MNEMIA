# Contrôle de LOT01 (sous-axe 1.3), 17/12/2026

Rapporté par TCHAKOENG DANDE Sosthène, intégré depuis la branche `axe1/tchakoueng-franky-classes-protocole-boites-yolo`.

- Outil : LabelImg (repli prévu), export YOLO. Adresse CVAT non reçue.
- Règle appliquée : guide d'annotation v1.1.
- Script : check_yolo_export.py (sous-axe 1.1).
- Résultat rapporté : 0 erreur, 0 avertissement.
- Les images et les labels de LOT01 ne sont pas versionnés.
- Limite : contrôle de format seulement ; l'accord avec le contrôleur reste à mesurer.

## Sortie du script
Images : 15 | Annotations : 15
Erreurs : 0 | Avertissements : 0 | Pages avec zone(s) absente(s) : 0

## À refaire avec la règle outillée
`python -m sous_axe_1_3_detection.format_yolo.verifier_export <images> <labels>` contrôle en plus la taille minimale et la règle d'une boîte par classe ; à relancer sur LOT01 avant la fusion des lots.
