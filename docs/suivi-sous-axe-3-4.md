# Suivi du sous-axe 3.4 : tests et assurance qualité

- Projet : MNEMIA (AXE3)
- Auteur : TASSI NOUYADJAM Christian Jovis
- Mis à jour le : 15 décembre 2026

## 1. Contexte et état

- MNEMIA (*Archiver · Rechercher · Explorer*) structure les mémoires
  académiques grâce à l'IA. La fiabilité des écrans et des parcours
  est essentielle pour un usage réel.
- **État au 15 décembre :** aucune application n'est déployée. Ce
  fichier pose le plan de test avant l'arrivée des écrans.
- **Aucun résultat n'est inscrit** tant qu'un test n'a pas été
  exécuté : tous les statuts partent à « À exécuter ».
- **Références :** charte dans le dossier`Charte_Graphique_Minimalist_MNEMIA/ (à la racine du dépôt).`, maquettes
  du sous-axe 3.1, cahier des charges (recette, règles de gestion),
  dossier de conception.

## 2. Comment utiliser ce plan

- **Statuts :** À exécuter, Réussi, Échoué.
- **Anomalie :** une *issue* GitHub par anomalie, avec l'écran,
  l'appareil, le navigateur, les étapes, le résultat attendu, le
  résultat obtenu et une capture.
- **Appareil de référence :** smartphone Android.

## 3. Recette du cahier des charges

| N° | Test | Attendu |
|---|---|---|
| R1 | Un étudiant appelle l'import | Accès refusé par le serveur |
| R2 | L'administrateur importe un PDF | Fiche « à vérifier » créée |
| R3 | Une facture est importée | Classée « autre », non publiée |
| R4 | Une fiche est publiée | Visible dans les résultats |
| R5 | Une page de garde connue est déposée | Le bon mémoire arrive en premier |
| R6 | Un mémoire sous embargo est ouvert | Lecture refusée |
| R7 | L'application est ouverte sur téléphone | Lisible et installable |
| R8 | Question sans réponse (assistant) | « Je ne sais pas » |

R8 ne s'applique que si l'assistant conversationnel est livré (option
« Plus »). Pour R6, le refus s'étend à l'assistant s'il existe.

## 4. Les 12 cas d'états et d'erreurs

| N° | Cas | Attendu |
|---|---|---|
| E1 | Chargement | Indicateur avec libellé |
| E2 | Aucun résultat | Message et recherche par mots |
| E3 | Accès refusé | Écran dédié avec libellé |
| E4 | Compte en attente ou bloqué | Statut explicite (5 échecs : blocage) |
| E5 | Fichier de plus de 50 Mo | Rejet motivé |
| E6 | Format interdit | Rejet motivé (PDF, JPG, PNG seuls) |
| E7 | Page illisible | Demande d'une meilleure image |
| E8 | Document qui n'est pas un mémoire | « Autre », non publié, saisie manuelle |
| E9 | Doublon probable | Alerte avant publication |
| E10 | Relance d'un import | Sans créer de doublon |
| E11 | Confidentiel ou sous embargo | Lecture refusée, date de levée |
| E12 | Champs douteux ou vides | Signalés, jamais inventés |

## 5. Droits par rôle

- **Étudiant et enseignant :** fiches publiées seulement (RG01) ;
  import refusé.
- **Enseignant :** l'entrée « Mes encadrements » est visible.
- **Personnel administratif :** import, revue, modification,
  publication, confidentialité ; pas de restauration.
- **Administrateur :** tout ce qui précède, plus la restauration d'un
  mémoire archivé, les comptes, les listes et les sauvegardes.
- **Contrôle côté serveur :** un appel direct non autorisé donne un
  accès refusé, même si le bouton est masqué.
- **Cumul de rôles :** les menus de chaque rôle apparaissent.

## 6. Parcours, performances et compatibilité

- **Clics :** 3 au plus pour ouvrir un PDF depuis la liste.
- **Vitesse :** recherche en moins de 3 s ; page traitée en moins de
  30 s (cibles du cahier, sans GPU).
- **Navigation :** retour possible partout, aucune impasse.
- **PWA :** installation possible ; lecteur PDF en plein écran.
- **Écrans :** téléphone en priorité, puis tablette et ordinateur.
- **Navigateurs :** versions récentes de Chrome, Firefox, Edge et
  Safari.

## 7. Conformité à la charte

- Police Manrope seule ; Encre forestière, Argile solaire, fond et
  cartes de la charte ; champs arrondis à 8 px.
- Icônes vectorielles, aucun emoji.
- Chaque état affiché avec un libellé écrit.
- **Vigilance contraste** (calculé sur les couleurs de la charte) :

| Paire de couleurs | Rapport |
|---|---|
| Encre sur Argile | 5,07:1 (conforme) |
| Argile ou blanc sur blanc ou Argile | 2,16:1 (faible) |
| Bordure `#CBD5E1` sur blanc | 1,48:1 (faible) |
| Bordure `#E2E8F0` sur blanc | 1,23:1 (faible) |

Ces points sont à signaler si la lecture est gênante sur téléphone.
La charte n'est pas modifiée par ce plan.

## 8. Points issus des maquettes à revérifier

- Plus de texte qui se chevauche.
- Vue mobile et PWA présente.
- Formulaire de saisie manuelle d'une fiche.
- Motif de refus d'une fiche (suggestion, non exigé).
- Écrans « accès refusé » et « compte bloqué ou en attente ».

## 9. Non-régression

- Avant `v0.5` (16 décembre) et avant `v1.0` (20 décembre) : rejouer
  R1 à R7 et E1 à E12.
- Consigner la date, l'appareil et le résultat de chaque passage.
