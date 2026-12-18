# Registre des anomalies et des questions ouvertes

Document vivant du sous-axe 3.4. Les anomalies d'exécution (bugs trouvés en testant le vrai backend ou la vraie interface) s'ajoutent à la suite avec la même structure. Les entrées ci-dessous viennent de la **revue des documents** (PDF des fonctionnalités et maquettes 17 et 18) : aucune anomalie d'exécution n'est encore enregistrée, car le backend et l'interface réels n'ont pas été testés.

Gravités : **Haute** = bloque ou expose la sécurité / les données ; **Moyenne** = comportement incorrect avec contournement ; **Mineure / Basse** = cosmétique ou confort.

| ID | Type | Tâche | Gravité | Titre | Description | Proposition / suite |
|---|---|---|---|---|---|---|
| ANO-01 | Anomalie de maquette | 18 | Mineure | Date de connexion postérieure à la date du jour | Maquette 18 : « Ngo Bassa Line » affiche une dernière connexion au 18 déc. 2026, alors que la date du jour est le 15 déc. 2026. Risque de reprendre la valeur telle quelle dans les données de démonstration. | Corriger la donnée de maquette ; le test UI-18-20 vérifie qu'aucune date future n'est affichée. |
| ANO-02 | Anomalie de maquette | 17 | Mineure | Indicateur « Encadrants » incohérent avec le tableau affiché | Maquette 17 : la carte annonce 18 encadrants mais le tableau n'en liste que 4 (54 mémoires cumulés). Rien n'indique si la liste est tronquée, paginée ou limitée aux premiers. | À trancher avec le sous-axe 3.1 (voir Q-02). |
| Q-01 | Question de spécification | 18 | Haute | Comportement du bouton « Refuser » | Le bouton existe sur la maquette 18, mais la fonction 18 du PDF ne cite que « valider », « désactiver », « supprimer ». Que devient la demande (suppression, statut « refusée »), un motif est-il saisi, l'intéressé est-il prévenu ? | Test TC-18-15 écrit avec l'hypothèse « inscription retirée, aucun compte créé ». À valider. |
| Q-02 | Question de spécification | 17 | Moyenne | Périmètre de la liste « Par encadrant » | Liste complète, N premiers, ou paginée ? La carte « Encadrants » compte-t-elle les encadrants ayant au moins un mémoire publié sur la période, ou tous ceux du référentiel (fonction 19) ? (hypothèse H5 : distincts avec au moins un mémoire sur la période). | À valider avant l'exécution manuelle de UI-17-06. |
| Q-03 | Question de spécification | 17 | Haute | Définition de « mémoire publié » pour les statistiques | Un mémoire publié mais confidentiel ou sous embargo est-il compté (H1 : oui) ? Un mémoire à plusieurs encadrants compte-t-il pour chacun (H2 : oui) ? Les années sans mémoire apparaissent-elles à zéro (H3 : oui, comme sur la maquette) ? La file « à vérifier » dépend-elle de la période (H4 : non) ? | Tests TC-17-15, -18, -22, -23, -27 écrits avec ces hypothèses. |
| Q-04 | Question de spécification | 18 | Haute | Réactivation et déblocage : aucune action prévue | Le PDF et la maquette n'offrent que « Désactiver ». Comment annuler une désactivation faite par erreur ? Quelle action sur un compte « Bloqué temporairement » (attendre, débloquer) ? | Proposer « Réactiver » et « Débloquer » ou documenter le contournement. |
| Q-05 | Question de spécification | 18 | Haute | Conséquences d'une suppression de compte | Que deviennent les liens avec les mémoires (auteur, encadrant), l'historique de chat et le journal ? Suppression définitive, anonymisation ? Une confirmation est-elle requise (recommandé) ? | Précision nécessaire avant d'écrire le test d'intégrité des données (aujourd'hui : TC-18-53 vérifie seulement la disparition du compte). |
| Q-06 | Question de spécification | 18 | Moyenne | Initialisation du mot de passe d'un compte créé | Lien d'activation par e-mail ou mot de passe provisoire ? Quels rôles peuvent être attribués à la création (personnel seulement, ou tous) ? | Hypothèse H8 : lien d'activation, aucun secret retourné par l'API (TC-18-17, -21). |
| Q-07 | Question de spécification | 18 | Haute | Protection du dernier administrateur | Rien n'interdit à un administrateur de se retirer son rôle, de se désactiver ou de se supprimer, ce qui peut verrouiller la plateforme (hypothèse H6 : interdit). | Tests TC-18-43, -44, -56 écrits avec cette règle ; à confirmer par le sous-axe 2.1. |
| Q-08 | Question de conception | 18 | Haute | Effet immédiat des changements de rôle et des désactivations | Avec un JWT en cookie, un jeton émis avant le retrait d'un rôle peut rester valide. Exigence proposée (H7) : les rôles et le statut sont relus à chaque requête, ou le jeton est révoqué. | Tests TC-17-31, TC-18-38, -39, -51, -54. Point à valider avec le sous-axe 2.1 ; risque de sécurité élevé s'il n'est pas traité. |
| Q-09 | Question de spécification | 18 | Basse | Tri et pagination de « Tous les comptes » | Tri par défaut, nombre de lignes par page et comportement avec plusieurs centaines de comptes ne sont pas définis. | Tester avec 500 comptes une fois la règle fixée (TC-18-40 mesure aujourd'hui 6 comptes). |
| Q-10 | Question de périmètre | 17 | Basse | Statistiques marquées « (Plus) » | La fonction 17 est une fonction « Plus » alors que la 18 ne l'est pas. | La tâche 18 est testée en priorité haute ; la 17 en priorité moyenne/haute selon la décision du pilotage. |

## Hypothèses retenues dans les tests (à confirmer)

| Réf. | Hypothèse | Tests concernés |
|---|---|---|
| H1 | Un mémoire publié sous embargo ou confidentiel est compté dans les statistiques | TC-17-18 |
| H2 | Un mémoire à plusieurs encadrants compte pour chacun d'eux | TC-17-15 |
| H3 | Les années sans mémoire de la période s'affichent à zéro | TC-17-22, -23 |
| H4 | « Fiches à vérifier » est un état courant, indépendant de la période | TC-17-27 |
| H5 | Les cartes Filières et Encadrants comptent les valeurs distinctes ayant au moins un mémoire publié sur la période | TC-17-10, -17 |
| H6 | Un administrateur ne peut ni se retirer son rôle, ni se désactiver, ni se supprimer | TC-18-43, -44, -56 |
| H7 | Rôles et statut sont relus à chaque requête : retrait de rôle et désactivation sont immédiats | TC-17-31, TC-18-38, -39, -51, -54 |
| H8 | Un compte créé ou validé reçoit un lien d'activation ; l'API ne renvoie jamais de mot de passe ni de hash | TC-18-17, -21 |
