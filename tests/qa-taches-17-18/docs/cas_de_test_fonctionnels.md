# Cas de test fonctionnels — tâches 17 (Statistiques) et 18 (Comptes et rôles)

Sous-axe 3.4 — Tests & assurance qualité. Deux familles de cas :

- **Cas automatisés (`TC-xx-yy`)** : exécutés par `python -m unittest discover -s tests -t . -v` (dossier `tests/`).
- **Cas d'interface manuels (`UI-xx-yy`)** : à dérouler sur l'application React, écran par écran, avec la maquette (`docs/maquettes/ecran_17_statistiques.png` et `docs/maquettes/ecran_18_comptes_roles.png`) comme référence. Statut initial : **À exécuter** (l'interface n'existe pas encore à la date de rédaction).

Jeu de données de référence : `fixtures/seed_test_data.json` (6 comptes, 3 inscriptions en attente, 14 mémoires dont 10 publiés). Mot de passe de tous les comptes de test : `Test#2026pwd`.

## 1. Cas d'interface manuels

### Tâche 17 — Statistiques (Plus)

![Maquette Tâche 17 — Statistiques](maquettes/ecran_17_statistiques.png)

| ID | Écran | Cas | Étapes | Résultat attendu | Priorité | Statut |
|---|---|---|---|---|---|---|
| UI-17-01 | Cadre de navigation | Menu Statistiques selon le rôle | Se connecter successivement en étudiant, enseignant seul, personnel administratif, administrateur. | Le menu « Statistiques » (section GÉRER) n'apparaît que pour personnel administratif et administrateur. | Haute | À exécuter |
| UI-17-02 | Accès direct | Accès par URL par un rôle non autorisé | Connecté en étudiant, saisir l'URL de la page Statistiques. | Page d'état « Accès refusé » en français ; aucune donnée statistique affichée. | Haute | À exécuter |
| UI-17-03 | Statistiques | Cartes d'indicateurs | Ouvrir Statistiques en personnel administratif. | 4 cartes : Mémoires publiés, Fiches à vérifier, Filières, Encadrants ; valeurs égales à celles de l'API (jeu de test : 10 / 2 / 3 / 4). | Haute | À exécuter |
| UI-17-04 | Statistiques | Graphique « Mémoires publiés par année » | Observer le graphique. | Une barre par année de la période, valeur affichée au-dessus, années en abscisse ; l'année en cours est mise en évidence avec la note « année en cours ». | Haute | À exécuter |
| UI-17-05 | Statistiques | Bloc « Par filière » | Observer les barres horizontales. | Une ligne par filière avec son total ; longueurs proportionnelles aux valeurs ; somme = « Mémoires publiés ». | Moyenne | À exécuter |
| UI-17-06 | Statistiques | Tableau « Par encadrant » | Observer le tableau. | Colonnes Encadrant / Mémoires, tri décroissant ; si la liste est tronquée, un indicateur le précise (voir Q-02). | Moyenne | À exécuter |
| UI-17-07 | Statistiques | Sélecteur de période | Changer la période (ex. 2024 – 2025). | Cartes, graphique, filières et encadrants se mettent à jour ensemble ; aucun mélange d'anciennes et nouvelles valeurs. | Haute | À exécuter |
| UI-17-08 | Statistiques | Période sans donnée | Choisir une période sans mémoire publié. | Message clair (ex. « Aucun mémoire publié sur cette période »), zéros cohérents, pas de « NaN », graphique vide propre. | Moyenne | À exécuter |
| UI-17-09 | États | Chargement, erreur serveur, connexion perdue | Ralentir puis couper le réseau pendant le chargement. | Indicateur de chargement, puis message d'erreur clair en français avec possibilité de réessayer ; pas d'écran blanc. | Moyenne | À exécuter |
| UI-17-10 | Cadre de navigation | Cohérence des badges | Comparer le badge du menu « Mémoires » et la carte « Fiches à vérifier ». | Les deux valeurs sont identiques. | Moyenne | À exécuter |
| UI-17-11 | Statistiques | Affichage mobile / PWA (360 px) | Ouvrir la page sur un écran étroit ou installée en PWA. | Pas de défilement horizontal de la page ; graphique lisible ; tableau accessible. | Moyenne | À exécuter |
| UI-17-12 | Statistiques | Lisibilité et accessibilité | Contrôler contrastes, navigation clavier, lecture des valeurs sans la couleur. | Valeurs toujours écrites en chiffres ; contraste suffisant ; ordre de tabulation logique. | Basse | À exécuter |
| UI-17-13 | Statistiques | Conformité à la charte graphique | Comparer avec la maquette 17 et la charte (police Manrope). | Police, couleurs, espacements et libellés conformes à la maquette. | Basse | À exécuter |

### Tâche 18 — Comptes et rôles

![Maquette Tâche 18 — Comptes et rôles](maquettes/ecran_18_comptes_roles.png)

| ID | Écran | Cas | Étapes | Résultat attendu | Priorité | Statut |
|---|---|---|---|---|---|---|
| UI-18-01 | Cadre de navigation | Section ADMINISTRER réservée | Se connecter en personnel administratif puis en administrateur. | « Comptes et rôles » visible uniquement pour l'administrateur ; badge = nombre d'inscriptions en attente. | Haute | À exécuter |
| UI-18-02 | Accès direct | Accès par URL par un non-administrateur | Connecté en personnel administratif, saisir l'URL de Comptes et rôles. | Page « Accès refusé » en français ; aucune donnée de compte visible. | Haute | À exécuter |
| UI-18-03 | Comptes et rôles | Tableau « Inscriptions en attente » | Ouvrir la page (jeu de test : 3 inscriptions). | Colonnes Personne (nom + e-mail), Profil, Matricule / grade, Adresse (Confirmée / Non confirmée), Décision ; compteur « 3 ». | Haute | À exécuter |
| UI-18-04 | Comptes et rôles | Valider impossible si adresse non confirmée | Observer la ligne « Talla Brice » (non confirmée). | Bouton « Valider » désactivé (aspect grisé, non cliquable, explication au survol ou au clavier) ; « Refuser » reste actif. | Haute | À exécuter |
| UI-18-05 | Comptes et rôles | Valider une inscription confirmée | Cliquer « Valider » sur « Abessolo Junior ». | Message de succès ; ligne retirée des inscriptions ; compteur et badge passent à 2 ; le compte apparaît dans « Tous les comptes » avec le rôle Étudiant et le statut Actif. | Haute | À exécuter |
| UI-18-06 | Comptes et rôles | Refuser une inscription | Cliquer « Refuser » sur une inscription. | Comportement conforme à la décision sur Q-01 (confirmation, motif éventuel) ; ligne retirée ; aucun compte créé. | Haute | À exécuter |
| UI-18-07 | Comptes et rôles | Double clic / double envoi | Double-cliquer rapidement « Valider ». | Une seule validation, un seul compte créé, pas d'erreur affichée à l'utilisateur. | Moyenne | À exécuter |
| UI-18-08 | Création de compte | Créer un compte du personnel — cas nominal | Cliquer « Créer un compte du personnel », renseigner nom, e-mail et rôle, valider. | Compte créé, visible dans la liste avec le bon rôle ; message de succès ; information claire sur l'envoi du lien d'activation. | Haute | À exécuter |
| UI-18-09 | Création de compte | Création — erreurs de saisie | Tester e-mail invalide, e-mail déjà utilisé, nom vide, aucun rôle. | Message précis en français sous chaque champ concerné ; aucune création ; les données saisies sont conservées. | Haute | À exécuter |
| UI-18-10 | Comptes et rôles | Liste « Tous les comptes » | Observer le tableau. | Colonnes Nom, Rôles (pastilles, cumul visible), Statut (Actif / Bloqué temporairement / Désactivé), Connexion, bouton « Rôles ». | Haute | À exécuter |
| UI-18-11 | Comptes et rôles | Recherche par nom ou adresse | Saisir « bassa », puis « kamga.sylvie », puis un texte inexistant. | Filtrage immédiat et insensible à la casse ; message « Aucun compte trouvé » si vide. | Moyenne | À exécuter |
| UI-18-12 | Rôles du compte | Ouverture du panneau des rôles | Cliquer « Rôles » sur « Pr. Mbarga Étienne ». | Panneau avec le nom du compte, 4 rôles et leur description ; cases cochées = rôles actuels (Enseignant, Personnel administratif). | Haute | À exécuter |
| UI-18-13 | Rôles du compte | Cumul et retrait de rôles | Cocher/décocher des rôles puis « Enregistrer les rôles ». | Message de succès ; pastilles de la liste mises à jour ; l'ordre et les libellés sont conservés. | Haute | À exécuter |
| UI-18-14 | Rôles du compte | Fermer sans enregistrer | Modifier des cases puis fermer avec la croix. | Aucun changement enregistré ; la réouverture affiche les rôles d'origine. | Moyenne | À exécuter |
| UI-18-15 | Rôles du compte | Aucun rôle coché | Décocher tous les rôles puis enregistrer. | Enregistrement refusé avec message clair (au moins un rôle) ; rôles inchangés. | Haute | À exécuter |
| UI-18-16 | Rôles du compte | Effet des rôles sur les menus (lien tâche 5) | Modifier les rôles d'un utilisateur connecté ailleurs, puis lui faire recharger la page. | Ses menus et ses accès correspondent immédiatement aux nouveaux rôles. | Haute | À exécuter |
| UI-18-17 | Rôles du compte | Désactiver un compte | Cliquer « Désactiver le compte » puis confirmer. | Demande de confirmation ; statut « Désactivé » ; l'utilisateur ne peut plus se connecter. | Haute | À exécuter |
| UI-18-18 | Rôles du compte | Supprimer un compte | Cliquer « Supprimer ». | Confirmation explicite mentionnant le caractère définitif ; après confirmation le compte disparaît ; annulation possible sans effet. | Haute | À exécuter |
| UI-18-19 | Rôles du compte | Protection de son propre compte | Ouvrir le panneau de son propre compte administrateur. | Désactiver, supprimer et retrait du rôle Administrateur impossibles, avec explication (hypothèse H6). | Haute | À exécuter |
| UI-18-20 | Comptes et rôles | Dates de connexion | Observer la colonne Connexion pour des comptes jamais connectés, connectés aujourd'hui, hier, à une date passée. | Libellés cohérents (« Aujourd'hui », « Hier », date) ; jamais de date future (voir ANO-01) ; compte jamais connecté signalé clairement. | Basse | À exécuter |
| UI-18-21 | Comptes et rôles | Affichage mobile / PWA (360 px) | Ouvrir la page sur un écran étroit. | Tableaux défilables sans casser la page ; panneau des rôles utilisable (plein écran ou tiroir). | Moyenne | À exécuter |
| UI-18-22 | Comptes et rôles | Conformité à la charte graphique | Comparer avec la maquette 18. | Police Manrope, couleurs, boutons principaux/secondaires et pastilles de statut conformes. | Basse | À exécuter |

## 2. Cas automatisés

### Tâche 17 — Statistiques (Plus) (28 tests)

| ID | Catégorie | Niveau | Priorité | Vérification | Fichier |
|---|---|---|---|---|---|
| TC-17-01 | Droits d'accès | API / fonctionnel | Haute | Visiteur non connecte refuse | test_tache17_statistiques.py |
| TC-17-02 | Droits d'accès | API / fonctionnel | Haute | Etudiant refuse | test_tache17_statistiques.py |
| TC-17-03 | Droits d'accès | API / fonctionnel | Haute | Enseignant seul refuse | test_tache17_statistiques.py |
| TC-17-04 | Droits d'accès | API / fonctionnel | Haute | Personnel administratif autorise | test_tache17_statistiques.py |
| TC-17-05 | Droits d'accès | API / fonctionnel | Haute | Administrateur autorise | test_tache17_statistiques.py |
| TC-17-06 | Droits d'accès | API / fonctionnel | Haute | Compte desactive ne voit rien | test_tache17_statistiques.py |
| TC-17-07 | Droits d'accès | API / fonctionnel | Haute | Lecture seule | test_tache17_statistiques.py |
| TC-17-10 | Exactitude des chiffres | API / fonctionnel | Haute | Indicateurs globaux | test_tache17_statistiques.py |
| TC-17-11 | Exactitude des chiffres | API / fonctionnel | Haute | Seuls les memoires publies sont comptes | test_tache17_statistiques.py |
| TC-17-12 | Exactitude des chiffres | API / fonctionnel | Haute | Repartition par annee | test_tache17_statistiques.py |
| TC-17-13 | Exactitude des chiffres | API / fonctionnel | Haute | Annees en ordre croissant | test_tache17_statistiques.py |
| TC-17-14 | Exactitude des chiffres | API / fonctionnel | Haute | Repartition par filiere | test_tache17_statistiques.py |
| TC-17-15 | Exactitude des chiffres | API / fonctionnel | Haute | Repartition par encadrant memoire a deux encadrants | test_tache17_statistiques.py |
| TC-17-16 | Exactitude des chiffres | API / fonctionnel | Haute | Encadrants tries par nombre decroissant | test_tache17_statistiques.py |
| TC-17-17 | Exactitude des chiffres | API / fonctionnel | Haute | Coherence entre les trois vues | test_tache17_statistiques.py |
| TC-17-18 | Exactitude des chiffres | API / fonctionnel | Haute | Memoire sous embargo publie est compte | test_tache17_statistiques.py |
| TC-17-19 | Exactitude des chiffres | API / fonctionnel | Haute | Aucun champ sensible expose | test_tache17_statistiques.py |
| TC-17-20 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Periode bornes incluses | test_tache17_statistiques.py |
| TC-17-21 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Une seule annee | test_tache17_statistiques.py |
| TC-17-22 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Periode sans memoire renvoie des zeros | test_tache17_statistiques.py |
| TC-17-23 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Annees sans memoire dans la periode presentes a zero | test_tache17_statistiques.py |
| TC-17-24 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Periode inversee refusee | test_tache17_statistiques.py |
| TC-17-25 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Valeurs non numeriques refusees | test_tache17_statistiques.py |
| TC-17-26 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Tentative injection sql ne provoque pas d erreur serveur | test_tache17_statistiques.py |
| TC-17-27 | Filtre de période et robustesse | API / fonctionnel | Moyenne | Indicateur a verifier independant de la periode | test_tache17_statistiques.py |
| TC-17-30 | Non-régression inter-tâches | Intégration | Haute | Publier une fiche met a jour les statistiques | test_tache17_statistiques.py |
| TC-17-31 | Non-régression inter-tâches | Intégration | Haute | Retrait du role personnel ferme l acces immediatement | test_tache17_statistiques.py |
| TC-17-40 | Performance | Non fonctionnel | Moyenne | Temps de reponse statistiques | test_performance_securite.py |

### Tâche 18 — Comptes et rôles (53 tests)

| ID | Catégorie | Niveau | Priorité | Vérification | Fichier |
|---|---|---|---|---|---|
| TC-18-01 | Droits d'accès | API / fonctionnel | Haute | Visiteur non connecte refuse | test_tache18_comptes_roles.py |
| TC-18-02 | Droits d'accès | API / fonctionnel | Haute | Seul l administrateur a acces | test_tache18_comptes_roles.py |
| TC-18-03 | Droits d'accès | API / fonctionnel | Haute | Actions d ecriture refusees aux non administrateurs | test_tache18_comptes_roles.py |
| TC-18-04 | Droits d'accès | API / fonctionnel | Haute | Escalade de privileges sur soi meme impossible | test_tache18_comptes_roles.py |
| TC-18-10 | Inscriptions en attente | API / fonctionnel | Haute | Liste des inscriptions avec statut de confirmation | test_tache18_comptes_roles.py |
| TC-18-11 | Inscriptions en attente | API / fonctionnel | Haute | Valider un etudiant confirme cree un compte actif role etudiant | test_tache18_comptes_roles.py |
| TC-18-12 | Inscriptions en attente | API / fonctionnel | Haute | Valider un enseignant donne le role enseignant | test_tache18_comptes_roles.py |
| TC-18-13 | Inscriptions en attente | API / fonctionnel | Haute | Valider une adresse non confirmee est refuse | test_tache18_comptes_roles.py |
| TC-18-14 | Inscriptions en attente | API / fonctionnel | Haute | Double validation ne cree pas de doublon | test_tache18_comptes_roles.py |
| TC-18-15 | Inscriptions en attente | API / fonctionnel | Haute | Refuser une inscription ne cree aucun compte | test_tache18_comptes_roles.py |
| TC-18-16 | Inscriptions en attente | API / fonctionnel | Haute | Inscription inexistante | test_tache18_comptes_roles.py |
| TC-18-17 | Inscriptions en attente | API / fonctionnel | Haute | Le nouveau compte valide peut se connecter apres activation | test_tache18_comptes_roles.py |
| TC-18-20 | Création de compte du personnel | API / fonctionnel | Haute | Creation nominale | test_tache18_comptes_roles.py |
| TC-18-21 | Création de compte du personnel | API / fonctionnel | Haute | La reponse ne contient ni mot de passe ni hash | test_tache18_comptes_roles.py |
| TC-18-22 | Création de compte du personnel | API / fonctionnel | Haute | Adresse deja utilisee refusee sans tenir compte de la casse | test_tache18_comptes_roles.py |
| TC-18-23 | Création de compte du personnel | API / fonctionnel | Haute | Donnees invalides refusees | test_tache18_comptes_roles.py |
| TC-18-24 | Création de compte du personnel | API / fonctionnel | Haute | Creation avec roles cumules | test_tache18_comptes_roles.py |
| TC-18-30 | Attribution et retrait des rôles | API / fonctionnel | Haute | Cumul de plusieurs roles | test_tache18_comptes_roles.py |
| TC-18-31 | Attribution et retrait des rôles | API / fonctionnel | Haute | Retrait d un role conserve les autres | test_tache18_comptes_roles.py |
| TC-18-32 | Attribution et retrait des rôles | API / fonctionnel | Haute | Au moins un role obligatoire | test_tache18_comptes_roles.py |
| TC-18-33 | Attribution et retrait des rôles | API / fonctionnel | Haute | Role inconnu ou type incorrect refuse | test_tache18_comptes_roles.py |
| TC-18-34 | Attribution et retrait des rôles | API / fonctionnel | Haute | Doublons dans la liste ignores | test_tache18_comptes_roles.py |
| TC-18-35 | Attribution et retrait des rôles | API / fonctionnel | Haute | Operation idempotente | test_tache18_comptes_roles.py |
| TC-18-36 | Attribution et retrait des rôles | API / fonctionnel | Haute | Compte inexistant | test_tache18_comptes_roles.py |
| TC-18-37 | Attribution et retrait des rôles | API / fonctionnel | Haute | Les roles modifies sont visibles dans me pour l utilisateur | test_tache18_comptes_roles.py |
| TC-18-38 | Attribution et retrait des rôles | API / fonctionnel | Haute | Nouveau role effectif immediatement | test_tache18_comptes_roles.py |
| TC-18-39 | Attribution et retrait des rôles | API / fonctionnel | Haute | Retrait du role administrateur effectif immediatement | test_tache18_comptes_roles.py |
| TC-18-40 | Performance | Non fonctionnel | Moyenne | Temps de reponse liste des comptes | test_performance_securite.py |
| TC-18-41 | Sécurité de session | Sécurité | Haute | Cookie de session httponly samesite secure | test_performance_securite.py |
| TC-18-42 | Sécurité de session | Sécurité | Haute | Jetons falsifies ou sans signature refuses | test_performance_securite.py |
| TC-18-43 | Attribution et retrait des rôles | API / fonctionnel | Haute | Un administrateur ne peut pas se retirer son propre role | test_tache18_comptes_roles.py |
| TC-18-44 | Attribution et retrait des rôles | API / fonctionnel | Haute | Il reste toujours au moins un administrateur actif | test_tache18_comptes_roles.py |
| TC-18-50 | Désactivation et suppression | API / fonctionnel | Haute | Compte desactive ne peut plus se connecter | test_tache18_comptes_roles.py |
| TC-18-51 | Désactivation et suppression | API / fonctionnel | Haute | Session ouverte coupee des la desactivation | test_tache18_comptes_roles.py |
| TC-18-52 | Désactivation et suppression | API / fonctionnel | Haute | Compte desactive conserve ses donnees | test_tache18_comptes_roles.py |
| TC-18-53 | Désactivation et suppression | API / fonctionnel | Haute | Suppression retire le compte et bloque la connexion | test_tache18_comptes_roles.py |
| TC-18-54 | Désactivation et suppression | API / fonctionnel | Haute | Session ouverte coupee apres suppression | test_tache18_comptes_roles.py |
| TC-18-55 | Désactivation et suppression | API / fonctionnel | Haute | Suppression deux fois | test_tache18_comptes_roles.py |
| TC-18-56 | Désactivation et suppression | API / fonctionnel | Haute | Un administrateur ne peut pas se desactiver ni se supprimer | test_tache18_comptes_roles.py |
| TC-18-57 | Désactivation et suppression | API / fonctionnel | Haute | Comptes inexistants | test_tache18_comptes_roles.py |
| TC-18-60 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Liste complete avec nom roles statut connexion | test_tache18_comptes_roles.py |
| TC-18-61 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Aucun secret dans la liste | test_tache18_comptes_roles.py |
| TC-18-62 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Recherche par nom insensible a la casse | test_tache18_comptes_roles.py |
| TC-18-63 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Recherche par adresse | test_tache18_comptes_roles.py |
| TC-18-64 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Recherche sans resultat | test_tache18_comptes_roles.py |
| TC-18-65 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Caracteres speciaux sans erreur serveur | test_tache18_comptes_roles.py |
| TC-18-66 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Compte bloque apres 5 echecs apparait bloque temporairement | test_tache18_comptes_roles.py |
| TC-18-67 | Liste, recherche et statuts | API / fonctionnel | Moyenne | Statut desactive visible | test_tache18_comptes_roles.py |
| TC-18-70 | Traçabilité (lien tâche 20) | Intégration | Moyenne | Modification de roles journalisee | test_tache18_comptes_roles.py |
| TC-18-71 | Traçabilité (lien tâche 20) | Intégration | Moyenne | Desactivation et suppression journalisees | test_tache18_comptes_roles.py |
| TC-18-72 | Traçabilité (lien tâche 20) | Intégration | Moyenne | Creation et validation journalisees | test_tache18_comptes_roles.py |
| TC-18-73 | Traçabilité (lien tâche 20) | Intégration | Moyenne | Tentative refusee journalisee en echec | test_tache18_comptes_roles.py |
| TC-18-74 | Traçabilité (lien tâche 20) | Intégration | Moyenne | Le journal n est pas accessible aux autres roles | test_tache18_comptes_roles.py |

