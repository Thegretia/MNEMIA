# Journal du projet

> À rédiger. Contenu attendu (dossier de conception, §18) : décisions, checkpoints, changements, résultats mesurés et problèmes rencontrés.

## 17 déc. 2026 · Sous-axe 1.3 · Porte G3 (décision de repli)
- YOLOv8n entraîné sur le lot synthétique 1.1 « lot60b » (60 couvertures + 60 scans simulés, 84/18/18 images, découpage par document source).
- mAP@0,5 : val 1,000 ; test 1,000 (mAP@0,5:0,95 : 0,898 / 0,908). Seuil de repli 0,20 : **repli non déclenché**.
- Limite : données synthétiques régulières ; à confirmer sur des pages réelles annotées. Détail : `ai-service/axe1/docs/1_3_detection/repli_detection.md`.
