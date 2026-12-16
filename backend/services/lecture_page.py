def lire_page(contenu: bytes, type_fichier: str) -> dict:   # ici on branchera le modèle de l'axe 1
    # pour l'instant je renvoie une fausse fiche pour pouvoir tester
    return {
        "titre": "Archivage intelligent des mémoires",      # faux titre
        "auteurs": [],                                      # vide, je n'invente pas
        "encadrants": [],                                   # pareil
        "annee": None,                                      # année inconnue
    }