# Fiche du détecteur heuristique, version v0.5.0

## 1 Identité

Règles de mise en page écrites pour le projet, sans poids appris. Code du dépôt.

## 2 Usage prévu

Repérer les zones THEME, AUTEURS, ENCADRANTS et ANNEE sur la couverture d'un mémoire.

## 3 Conception

Règles écrites en inspectant les plis 1 à 3 ; le pli 0 de validation n'a jamais été regardé.

## 4 Performances

mAP@0,5 sur 45 couvertures de validation : 0,974 (IC bootstrap 0,926 à 1,000).

AP@0,5 par classe : THEME 0,970, AUTEURS 0,970, ENCADRANTS 1,000, ANNEE 0,956.

Temps CPU : 0,136 s par page.

YOLOv8n fait un peu mieux sans écart significatif ; il reste le candidat de repli (journal, D10).

## 5 Limites

Taillé pour les gabarits du générateur : à revoir sur les vrais gabarits avant toute conclusion.
