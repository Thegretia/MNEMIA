/**
 * lecteur-pdf.js : lecteur de mémoires en lecture seule, basé sur PDF.js 4.10.38
 * Fonctions : navigation entre les pages, zoom, recherche dans le texte.
 *
 * Utilisation :
 *   import { creerLecteurPDF } from './lecteur-pdf.js';
 *   const lecteur = await creerLecteurPDF(document.querySelector('#lecteur'), {
 *     url: '/api/memoires/42/fichier',
 *   });
 *   lecteur.allerALaPage(12);   // utilisable par le chatbot (tâche 10)
 *   lecteur.detruire();         // à appeler en quittant l'écran
 *
 * Le conteneur doit avoir une hauteur définie (ex. : height: 90vh).
 */

// Emplacement de PDF.js. Pour une PWA hors ligne, héberger ces fichiers localement.
const CDN = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38';

// Styles limités au lecteur grâce au préfixe "lp-"
const STYLES = `
.lp{display:flex;flex-direction:column;height:100%;font:14px system-ui;background:#e9ebee}
.lp-barre{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px;background:#fff;border-bottom:1px solid #ddd}
.lp-barre button,.lp-barre input{min-height:34px;border:1px solid #ccc;border-radius:6px;background:#fff;padding:0 10px}
.lp-barre button{cursor:pointer}
.lp-barre button:disabled{opacity:.4;cursor:default}
.lp-page{width:58px}
.lp-q{flex:1;min-width:120px}
.lp-zone{position:relative;flex:1}
.lp-defilement{position:absolute;inset:0;overflow:auto}
.lp-message{position:absolute;inset:0;display:grid;place-items:center;padding:24px;text-align:center}
.lp-message[hidden]{display:none}
`;

// Structure de l'interface : barre d'outils, zone de lecture, message d'état
const GABARIT = `
<div class="lp">
  <div class="lp-barre">
    <button data-a="prec" aria-label="Page précédente">‹</button>
    <input class="lp-page" type="number" min="1" value="1" aria-label="Numéro de page">
    <span>/ <span data-z="total">–</span></span>
    <button data-a="suiv" aria-label="Page suivante">›</button>
    <button data-a="moins" aria-label="Zoom arrière">−</button>
    <span data-z="zoom">–</span>
    <button data-a="plus" aria-label="Zoom avant">+</button>
    <button data-a="largeur">Ajuster</button>
    <input class="lp-q" type="search" placeholder="Rechercher dans le mémoire" aria-label="Recherche">
    <button data-a="occPrec" aria-label="Occurrence précédente">↑</button>
    <button data-a="occSuiv" aria-label="Occurrence suivante">↓</button>
    <span data-z="occ" aria-live="polite"></span>
  </div>
  <div class="lp-zone">
    <div class="lp-defilement"><div class="pdfViewer"></div></div>
    <div class="lp-message" role="status">Chargement du mémoire…</div>
  </div>
</div>`;

// Traduit une erreur technique en message clair pour l'utilisateur
function messageErreur(e) {
  if (e?.status === 401) return 'Veuillez vous connecter pour lire ce mémoire.';
  if (e?.status === 403) return "Accès refusé : ce mémoire est confidentiel ou sous embargo.";
  if (e?.status === 404 || e?.name === 'MissingPDFException') return 'Ce mémoire est introuvable.';
  if (e?.name === 'InvalidPDFException') return 'Ce fichier est illisible ou endommagé.';
  if (e?.name === 'PasswordException') return 'Ce fichier est protégé par un mot de passe.';
  if (!navigator.onLine || e?.status === 0) return 'Connexion perdue. Vérifiez votre réseau puis réessayez.';
  return "Le mémoire n'a pas pu être chargé. Veuillez réessayer.";
}

// Charge une feuille de style une seule fois
function chargerStyles() {
  if (document.getElementById('lp-styles')) return;
  const lien = Object.assign(document.createElement('link'), {
    rel: 'stylesheet', href: `${CDN}/web/pdf_viewer.css`,
  });
  const style = Object.assign(document.createElement('style'), {
    id: 'lp-styles', textContent: STYLES,
  });
  document.head.append(lien, style);
}

export async function creerLecteurPDF(conteneur, { url, headers = {}, withCredentials = true }) {
  chargerStyles();
  conteneur.innerHTML = GABARIT;

  // Raccourcis vers les éléments de l'interface
  const $ = (s) => conteneur.querySelector(s);
  const bouton = (a) => $(`[data-a="${a}"]`);
  const champPage = $('.lp-page'), champQ = $('.lp-q'), message = $('.lp-message');
  const controles = conteneur.querySelectorAll('.lp-barre button, .lp-barre input');
  const activer = (oui) => controles.forEach((c) => (c.disabled = !oui));
  activer(false);

  let tache, viewer, observateur;
  const arret = new AbortController(); // retire tous les écouteurs d'un coup
  const detruire = () => {
    arret.abort();
    observateur?.disconnect();
    viewer?.setDocument(null);
    tache?.destroy();
    conteneur.replaceChildren();
  };

  try {
    // Le module "viewer" de PDF.js exige que pdfjsLib soit chargé avant lui
    const pdfjs = await import(`${CDN}/build/pdf.min.mjs`);
    globalThis.pdfjsLib = pdfjs;
    const V = await import(`${CDN}/web/pdf_viewer.mjs`);

    // Le worker vient d'une autre origine : on le charge via un Blob local
    if (!pdfjs.GlobalWorkerOptions.workerPort) {
      const code = `import "${CDN}/build/pdf.worker.min.mjs";`;
      pdfjs.GlobalWorkerOptions.workerPort = new Worker(
        URL.createObjectURL(new Blob([code], { type: 'text/javascript' })), { type: 'module' });
    }

    // Assemblage du moteur : événements, liens internes, recherche, affichage
    const eventBus = new V.EventBus();
    const linkService = new V.PDFLinkService({ eventBus });
    const findController = new V.PDFFindController({ eventBus, linkService });
    viewer = new V.PDFViewer({
      container: $('.lp-defilement'), eventBus, linkService, findController,
      // Lecture seule : aucun outil d'annotation ni champ de formulaire modifiable
      annotationEditorMode: pdfjs.AnnotationEditorType.DISABLE,
      annotationMode: pdfjs.AnnotationMode.ENABLE,
    });
    linkService.setViewer(viewer);

    // Téléchargement du fichier (headers permet de transmettre un jeton JWT)
    tache = pdfjs.getDocument({ url, httpHeaders: headers, withCredentials, isEvalSupported: false });
    const doc = await tache.promise;

    // Synchronisation de l'interface avec l'état du lecteur
    const majPage = () => {
      const p = viewer.currentPageNumber;
      champPage.value = p;
      bouton('prec').disabled = p <= 1;
      bouton('suiv').disabled = p >= doc.numPages;
    };
    eventBus.on('pagesinit', () => { viewer.currentScaleValue = 'page-width'; });
    eventBus.on('pagechanging', majPage);
    eventBus.on('scalechanging', ({ scale }) => {
      $('[data-z="zoom"]').textContent = `${Math.round(scale * 100)} %`;
    });
    const majOccurrences = ({ matchesCount: { current, total } }) => {
      $('[data-z="occ"]').textContent = !champQ.value ? '' : total ? `${current} / ${total}` : 'Aucun résultat';
    };
    eventBus.on('updatefindmatchescount', majOccurrences);
    eventBus.on('updatefindcontrolstate', majOccurrences);

    viewer.setDocument(doc);
    linkService.setDocument(doc);
    await viewer.firstPagePromise;

    message.hidden = true;
    activer(true);
    $('[data-z="total"]').textContent = doc.numPages;
    champPage.max = doc.numPages;
    majPage();

    // Déplace le lecteur vers une page, en bornant la valeur entre 1 et le total
    const allerALaPage = (n) => {
      viewer.currentPageNumber = Math.min(Math.max(1, Math.trunc(n) || 1), doc.numPages);
      majPage();
    };

    // Lance une recherche ('') ou passe à l'occurrence suivante/précédente ('again')
    const rechercher = (type = '', arriere = false) => eventBus.dispatch('find', {
      source: conteneur, type, query: champQ.value, findPrevious: arriere,
      highlightAll: true, caseSensitive: false, entireWord: false, matchDiacritics: false,
    });

    // Actions associées aux boutons
    const actions = {
      prec: () => allerALaPage(viewer.currentPageNumber - 1),
      suiv: () => allerALaPage(viewer.currentPageNumber + 1),
      moins: () => (viewer.currentScale = Math.max(0.5, viewer.currentScale / 1.2)),
      plus: () => (viewer.currentScale = Math.min(4, viewer.currentScale * 1.2)),
      largeur: () => (viewer.currentScaleValue = 'page-width'),
      occPrec: () => rechercher('again', true),
      occSuiv: () => rechercher('again'),
    };
    const opt = { signal: arret.signal };
    conteneur.addEventListener('click', (e) => {
      actions[e.target.closest('[data-a]')?.dataset.a]?.();
    }, opt);
    champPage.addEventListener('change', () => allerALaPage(+champPage.value), opt);

    // Recherche déclenchée 300 ms après la dernière frappe
    let minuterie;
    champQ.addEventListener('input', () => {
      clearTimeout(minuterie);
      minuterie = setTimeout(() => {
        rechercher();
        if (!champQ.value) $('[data-z="occ"]').textContent = '';
      }, 300);
    }, opt);
    champQ.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') rechercher('again', e.shiftKey);
    }, opt);

    // Recalcule l'affichage quand la taille change (rotation du téléphone, etc.)
    observateur = new ResizeObserver(() => {
      if (viewer.currentScaleValue === 'page-width') viewer.currentScaleValue = 'page-width';
      viewer.update();
    });
    observateur.observe($('.lp-defilement'));

    return { allerALaPage, detruire };
  } catch (e) {
    // En cas d'échec : message en français, puis l'erreur remonte à l'application
    console.error(e);
    message.hidden = false;
    message.textContent = messageErreur(e);
    tache?.destroy();
    throw e;
  }
}