import { TAILLE_MAX_PDF } from "./fiche";

const TYPES_ACCEPTES = ["application/pdf", "image/jpeg", "image/png"];
const EXTENSIONS_ACCEPTEES = [".pdf", ".jpg", ".jpeg", ".png"];

/** Valeur de l'attribut `accept` du champ de dépôt. */
export const EXTENSIONS_PAGE = ".pdf,.jpg,.jpeg,.png";

/** Contrôle la page déposée pour la recherche : PDF, JPG ou PNG, non vide, 50 Mo au plus. */
export function controlerPageRecherche(fichier: File | undefined | null): string | null {
  if (!fichier) return "Choisissez un fichier.";
  const nom = fichier.name.toLowerCase();
  const formatAccepte = TYPES_ACCEPTES.includes(fichier.type) || EXTENSIONS_ACCEPTEES.some((e) => nom.endsWith(e));
  if (!formatAccepte) return "Format non accepté. Utilisez un PDF, un JPG ou un PNG.";
  if (fichier.size === 0) return "Le fichier est vide.";
  if (fichier.size > TAILLE_MAX_PDF) return "Le fichier dépasse 50 Mo.";
  return null;
}
