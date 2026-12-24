// Les tests décrivent l'affichage mobile (390 px). jsdom simule par défaut un écran de 1024 px :
// sans ce réglage, le menu latéral de grand écran s'afficherait pendant les tests.
const LARGEUR_TEST = 390;
const origine = typeof window.matchMedia === "function" ? window.matchMedia.bind(window) : undefined;

window.matchMedia = (requete: string): MediaQueryList => {
  if (origine && !/width/.test(requete)) return origine(requete);
  const min = /min-width:\s*(\d+)px/.exec(requete);
  const max = /max-width:\s*(\d+)px/.exec(requete);
  const matches = (!min || LARGEUR_TEST >= Number(min[1])) && (!max || LARGEUR_TEST <= Number(max[1]));
  return {
    matches,
    media: requete,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  };
};
