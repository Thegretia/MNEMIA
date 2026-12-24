import { Link } from "react-router-dom";
import type { SupervisedThesis } from "../../api/supervisions";
import { authorsLabel } from "../../utils/supervisions";

/** Carte d'un mémoire encadré : thème, auteur(s), filière. Ouvre la fiche via la route existante /memoires/:id. */
export function ThesisCard({ thesis }: { thesis: SupervisedThesis }) {
  const filiere = thesis.filiere?.code;
  return (
    <Link to={`/memoires/${encodeURIComponent(String(thesis.id))}`} className="thesis">
      <h4 className="thesis__title">{thesis.theme}</h4>
      <p className="thesis__meta">
        {authorsLabel(thesis)}
        {filiere && <> · <abbr title={thesis.filiere?.libelle ?? filiere}>{filiere}</abbr></>}
      </p>
    </Link>
  );
}
