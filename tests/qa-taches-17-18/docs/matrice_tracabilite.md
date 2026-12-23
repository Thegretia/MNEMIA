# Matrice de traçabilité

Exigence (PDF « Interfaces et fonctionnalités », maquettes) → cas de test. Chaque test automatisé est rattaché à au moins une exigence (vérifié par script lors de la génération de ce document).

| Exigence | Intitulé | Source | Maquette / écran | Cas de test |
|---|---|---|---|---|
| R17.1 | Statistiques par année | Fonction 17 | Maquette 17 (graphique) | TC-17-12, -13, -20 à -23 ; UI-17-04, -07 |
| R17.2 | Statistiques par filière | Fonction 17 | Maquette 17 (bloc filière) | TC-17-14, -17, -20 ; UI-17-05 |
| R17.3 | Statistiques par encadrant | Fonction 17 | Maquette 17 (tableau) | TC-17-15, -16, -20 ; UI-17-06 |
| R17.4 | Indicateurs globaux (publiés, à vérifier, filières, encadrants) | Maquette 17 | Cartes | TC-17-10, -11, -17, -18, -27 ; UI-17-03, -10 |
| R17.5 | Accès réservé au personnel administratif et à l'administrateur | PDF, section « Personnel administratif (et administrateur) » | Menu GÉRER | TC-17-01 à -07, -31 ; UI-17-01, -02 |
| R17.6 | Mise à jour après publication d'une fiche | Fonctions 15 et 17 | — | TC-17-30 |
| R17.7 | Robustesse des paramètres, performance | Qualité | — | TC-17-19, -24 à -26, -40 ; UI-17-08, -09 |
| R18.1 | Créer les comptes du personnel | Fonction 18 | Bouton « Créer un compte du personnel » | TC-18-20 à -24 ; UI-18-08, -09 |
| R18.2 | Valider les inscriptions en attente | Fonction 18 (+ fonctions 2 et 3) | Tableau des inscriptions | TC-18-10 à -17 ; UI-18-03 à -07 |
| R18.3 | Refuser une inscription | Maquette 18 uniquement | Bouton « Refuser » | TC-18-15, -16 ; UI-18-06 (voir Q-01) |
| R18.4 | Désactiver un compte | Fonction 18 | Panneau des rôles | TC-18-50 à -52, -56, -57 ; UI-18-17 |
| R18.5 | Supprimer un compte | Fonction 18 | Panneau des rôles | TC-18-53 à -57 ; UI-18-18 |
| R18.6 | Attribuer et retirer des rôles, cumul possible | Fonctions 5 et 18 | Panneau « Rôles du compte » | TC-18-30 à -39, -43, -44 ; UI-18-12 à -16 |
| R18.7 | Réservé à l'administrateur | PDF, section « Administrateur » | Menu ADMINISTRER | TC-18-01 à -04 ; UI-18-01, -02, -19 |
| R18.8 | Liste des comptes, recherche, statuts (Actif, Bloqué temporairement, Désactivé) | Maquette 18 (+ fonction 1) | Tableau « Tous les comptes » | TC-18-40, -60 à -67 ; UI-18-10, -11, -20 |
| R18.9 | Traçabilité des actions sensibles | Fonction 20 | Menu Journal | TC-18-70 à -74 |
| R18.10 | Sécurité de session et absence de fuite de secrets | Backend 2.1 | — | TC-18-21, -41, -42, -61 |
| RT.1 | Affichage adapté aux écrans, PWA, accessibilité et conformité à la charte graphique MNEMIA | Fonction 5 (PWA), charte graphique, répartition 3.1 | Maquettes 17 et 18 (`docs/maquettes/`) | UI-17-11 à -13 ; UI-18-21, -22 |
