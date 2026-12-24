import type { Plugin } from "postcss";

/**
 * Feuilles de style livrées avec des noms de classes déjà pris par app.css (.btn, .card, .eyebrow, body...).
 * Leurs règles sont limitées, à la compilation, au conteneur de leurs écrans : les fichiers restent tels quels.
 */
const SCOPES: Record<string, string> = {
  "/src/styles/auth.css": ".ecran-mot-de-passe",
  "/src/styles/gestion.css": ".ecran-gestion",
};

export const scopeCss: Plugin = {
  postcssPlugin: "mnemia-scope-css",
  Once(root) {
    const file = (root.source?.input.file ?? "").replace(/\\/g, "/");
    const key = Object.keys(SCOPES).find((k) => file.endsWith(k));
    if (!key) return;
    const scope = SCOPES[key];
    root.walkRules((rule) => {
      const parent = rule.parent;
      if (parent?.type === "atrule" && "name" in parent && String(parent.name).endsWith("keyframes")) return;
      rule.selectors = rule.selectors.map((s) => (s === ":root" || s === "body" ? scope : `${scope} ${s}`));
    });
  },
};
