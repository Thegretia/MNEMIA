# Contrôle de l'extraction native et de l'ingestion sur les vrais mémoires

Tâches J4 et J5 de MENEHENOUE Cyrielle. Code : `donnees_reelles/controle_ingestion.py`. Notebook Colab : `notebooks/1_4_menehenoue_controle_j4_j5.ipynb`. Tests : `tests/test_controle_ingestion.py` (6).

| Entrée | Sortie, dans `<prive>/controle_ingestion` | Publiable |
|---|---|---|
| dossiers privés de PDF et d'images | `docs.csv` : type (natif, scanné, mixte, corrompu), pages, couverture lisible | non |
| | `pages_j4.csv` : statut du texte de chaque page, sans texte | non |
| | `rendu_j5.csv` : dimensions, orientation, page blanche, temps | non |
| | `echecs.csv` : fichiers non ouverts | non |
| | `bilan_chiffre.json` : effectifs, taux avec intervalle de Wilson, temps | avec l'accord du responsable |

```bash
cd ai-service/axe1
python -m donnees_reelles.controle_ingestion --entree <dossier des mémoires> --prive <dossier privé> --echantillon 20
```

Une exécution interrompue reprend où elle s'est arrêtée. Les identifiants sont ceux du registre privé (`MNM-4XXXXX`), communs avec `donnees_reelles.inventaire` ; un chemin contenant « scelle » est exclu.

## État

- Contrôle du code sur 120 PDF synthétiques (21 décembre 2026) : 71 natifs et 49 scans, comme au manifeste, 0 échec, 360 pages rendues, toutes au format A4 en portrait, extraction native 0,2 ms par page en médiane.
- **Mesure sur les vrais mémoires : non faite.** Le notebook livré ne contient aucune sortie. Il ne pouvait pas s'exécuter : la cellule `%%writefile controle_reel.py` avait été commentée à l'export, donc `import controle_reel` échouait. Le code est maintenant un module du dépôt, que le notebook clone et appelle. La mesure est à lancer par une personne qui a accès au Drive.
