# Guide d'annotation v0 (à valider avec 1.3)
Format YOLO : `classe x_centre y_centre largeur hauteur`, normalisé entre 0 et 1.

| Id | Classe | Inclure | Exclure |
|---|---|---|---|
| 0 | theme | Toutes les lignes du titre, mention « THEME : » si elle est sur la même ligne | Filière, option, période de stage |
| 1 | auteurs | Tous les noms, en une boîte s'ils sont groupés | Le mot « Par » |
| 2 | encadrants | Noms et fonctions ; une boîte par bloc séparé (académiques, professionnels) | Titres de bloc (« Encadreurs ... : ») |
| 3 | annee | La ligne entière « Année Académique : AAAA/AAAA » | Dates de stage |

Règles : boîte serrée avec une petite marge ; aucun texte utile coupé (un bloc grisé peut servir de limite) ;
zone absente = aucune boîte ; page non-mémoire = fichier .txt vide ; ne pas redresser l'image après annotation ;
cas douteux notés dans le registre.
