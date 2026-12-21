# NOU MEDEM Nerge - Jour 2 (17/12) - MobileNetV3 : poids CNN et score_cnn par doc_id
Livrables : `mobilenetv3_best.pt`, `score_cnn.json` ({doc_id: P(memoire)}), `historique_entrainement.json`, `config_entrainement.json`, `rapport_validation_cnn.json`.

    pip install -r requirements.txt
    python entrainer_mobilenetv3.py --manifest documents.json --covers covers/ --out sortie/ --epochs 12 --pretrained

- Entrainement sur `train`, choix du checkpoint par F2 sur `validation` (favorise le rappel, objectif O1).
- Le split `test` n'est jamais charge (option `--autoriser-test` reservee au jour 5, avec validation du responsable).
- Graine fixee (42), perte ponderee pour classes desequilibrees. Entree : covers du jour 1.
- `--infer-only checkpoint.pt` pour l'inference seule.
