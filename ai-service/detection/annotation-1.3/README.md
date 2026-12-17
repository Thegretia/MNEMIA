# Annotation 1.3 — détection des champs de pages de garde

Ce dossier contient les classes YOLO, le protocole d'annotation, un vérificateur d'export et un exemple entièrement synthétique. Il est rattaché au composant `ai-service/detection` de l'axe 1.

Les identifiants de classes sont figés dans `config/classes.txt` et `config/classes.yaml` : ne pas les renuméroter. Le protocole complet est dans `docs/protocole_annotation.md`.

## Vérifier un export

```bash
python ai-service/detection/annotation-1.3/scripts/verifier_export.py chemin/images chemin/labels
```

Chaque image doit avoir un fichier `.txt` portant le même nom. Les vraies pages de garde, données personnelles et secrets ne doivent jamais être ajoutés au dépôt. Le contenu du dossier `examples/` est synthétique.
