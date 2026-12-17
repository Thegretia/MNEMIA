<?php
/**
 * lecteur-pdf.php : page de lecture d'un mémoire.
 *  - lecteur-pdf.php        affiche la page HTML
 *  - lecteur-pdf.php?pdf=1  envoie le contenu de memoire.pdf au lecteur
 */

// Chemin du mémoire, fixé côté serveur (jamais construit depuis une saisie utilisateur)
$chemin = __DIR__ . '/memoire.pdf';

if (isset($_GET['pdf'])) {
    // TODO : vérifier ici la session et les droits (confidentialité, embargo)
    // et répondre 401 ou 403 si l'accès n'est pas autorisé.

    // Fichier absent ou illisible : 404, que PDF.js traduit en message
    if (!is_file($chemin) || !is_readable($chemin)) {
        http_response_code(404);
        exit;
    }

    // En-têtes : type PDF, affichage dans la page, pas de mise en cache
    header('Content-Type: application/pdf');
    header('Content-Disposition: inline; filename="memoire.pdf"');
    header('Content-Length: ' . filesize($chemin));
    header('X-Content-Type-Options: nosniff');
    header('Cache-Control: private, no-store');

    // Envoi du fichier, puis arrêt pour ne pas ajouter le HTML à la suite
    readfile($chemin);
    exit;
}
?>
<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <!-- Adapte la page à la largeur de l'écran (mobile compris) -->
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>MNEMIA | Lecteur de mémoire</title>
  <style>
    /* La page occupe toute la fenêtre : en-tête en haut, lecteur en dessous */
    * { box-sizing: border-box; margin: 0; }
    body { height: 100vh; height: 100dvh; display: flex; flex-direction: column; font-family: system-ui; }
    header { padding: 12px 16px; background: #1f2937; color: #fff; }
    header h1 { font-size: 16px; font-weight: 600; }
    /* Le lecteur prend toute la hauteur restante */
    #lecteur { flex: 1; min-height: 0; }
  </style>
</head>
<body>
  <header><h1>MNEMIA : lecture du mémoire</h1></header>

  <!-- Le script PDF.js construit toute l'interface dans ce conteneur -->
  <main id="lecteur"></main>

  <script type="module">
    // Import du composant, situé dans le même dossier que cette page
    import { creerLecteurPDF } from './PDF.js';

    // Le PDF est demandé à PHP, qui décide de l'envoyer ou non
    creerLecteurPDF(document.querySelector('#lecteur'), { url: './lecteur-pdf.php?pdf=1' })
      // Le message d'erreur est déjà affiché par le composant : on journalise seulement
      .catch((erreur) => console.error('Ouverture impossible :', erreur));
  </script>
</body>
</html>
