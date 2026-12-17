# Annotation 1.3 — détection des champs de pages de garde

Le dossier `ai-service/axe1/sous_axe_1_3_detection/format_yolo/` contient les classes YOLO, un vérificateur d'export et un exemple entièrement synthétique ; le protocole d'annotation est dans `docs/1_3_detection/`. Il est rattaché au composant `ai-service/axe1/sous_axe_1_3_detection` de l'axe 1.

Les identifiants de classes sont figés dans `sous_axe_1_3_detection/format_yolo/config/classes.txt` et `config/classes.yaml` : ne pas les renuméroter. Le protocole complet est dans `docs/1_3_detection/protocole_annotation_boites.md`.

## Vérifier un export

```bash
python ai-service/axe1/sous_axe_1_3_detection/format_yolo/verifier_export.py chemin/images chemin/labels
```

Chaque image doit avoir un fichier `.txt` portant le même nom. Les vraies pages de garde, données personnelles et secrets ne doivent jamais être ajoutés au dépôt. Le contenu du dossier `sous_axe_1_3_detection/format_yolo/exemples/` est synthétique.
