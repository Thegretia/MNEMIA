import { useEffect, useState } from "react";
import { Check, LockKeyhole, X } from "lucide-react";
import { AdminPage } from "./AdminPage";
import { useRead } from "./useRead";

type Actor = { id: string; full_name: string };
type Log = {
  id: string;
  created_at: string;
  actor_name: string | null;
  actor_id: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  outcome: string;
};
type Page<T> = { items: T[]; page: number; page_size: number; total: number };
const actions = new Map(
  Object.entries({
    "reference.program_created": "Ajout d’une filière",
    "reference.program_updated": "Modification d’une filière",
    "reference.program_deleted": "Suppression d’une filière",
    "reference.year_created": "Ajout d’une année",
    "reference.year_updated": "Modification d’une année",
    "reference.year_deleted": "Suppression d’une année",
    "reference.teacher_created": "Ajout d’un enseignant",
    "reference.teacher_updated": "Modification d’un enseignant",
    "reference.teacher_deleted": "Suppression d’un enseignant",
    "role.granted": "Attribution d’un rôle",
    "role.revoked": "Retrait d’un rôle",
    "account.staff_created": "Création d’un compte du personnel",
    "account.validated": "Validation de compte",
    "account.deactivated": "Désactivation de compte",
    "account.reactivated": "Réactivation de compte",
    "account.unlocked": "Déblocage de compte",
    "account.deleted": "Suppression de compte",
    "account.password_change": "Changement de mot de passe",
    "account.password_reset": "Réinitialisation du mot de passe",
    "memory.access_update": "Modification des accès",
  }),
);
const targets = new Map(
  Object.entries({
    academic_year: "Année",
    program: "Filière",
    teacher: "Enseignant",
    user: "Compte",
    memory: "Mémoire",
    account: "Compte",
  }),
);
const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;
function target(log: Log) {
  const label = targets.get(log.target_type ?? "") ?? "Autre cible";
  return log.target_id && uuid.test(log.target_id)
    ? label + " · " + log.target_id.slice(0, 8)
    : log.target_type
      ? label
      : "—";
}
function outcome(value: string) {
  if (value === "success")
    return (
      <span className="audit-result">
        <Check size={14} /> Réussi
      </span>
    );
  if (value === "failure" || value === "denied")
    return (
      <span className="audit-result failed">
        <X size={14} /> {value === "denied" ? "Refusé" : "Échec"}
      </span>
    );
  return "Non précisé";
}
const format = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" });
function ActorFilter({ value, select }: { value: Actor | null; select: (actor: Actor | null) => void }) {
  const [query, setQuery] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setTerm(query.trim()), 300);
    return () => clearTimeout(timer);
  }, [query]);
  const search = term && term === query.trim() && !value;
  const { data, status } = useRead<Page<Actor>>(
    search ? "/admin/users?" + new URLSearchParams({ q: term, page_size: "10" }) : null,
  );
  return (
    <div className="actor-filter">
      <label>
        Acteur
        <input
          className="input"
          type="search"
          placeholder="Nom"
          aria-description="Sélectionnez un compte dans les résultats pour filtrer le journal."
          onKeyDown={(event) => {
            if (event.key === "Escape") setQuery("");
          }}
          maxLength={120}
          value={value?.full_name ?? query}
          onChange={(e) => {
            setQuery(e.target.value);
            if (value) select(null);
          }}
        />
      </label>
      {value && (
        <button className="clear-actor" aria-label="Retirer l’acteur" onClick={() => select(null)}>
          <X size={16} />
        </button>
      )}
      {search && (
        <div className="actor-options">
          {status}
          {data?.items.map((a) => (
            <button
              key={a.id}
              onClick={() => {
                select({ full_name: a.full_name, id: a.id });
                setQuery("");
              }}
            >
              {a.full_name} · {a.id.slice(0, 8)}
            </button>
          ))}
          {data && !data.total && <p>Aucun compte trouvé.</p>}
          {data && data.total > data.items.length && <p>Précisez le nom pour voir les autres comptes.</p>}
        </div>
      )}
    </div>
  );
}

const endpoint = "/admin/audit-logs";
function Audit() {
  const [actor, setActor] = useState<Actor | null>(null);
  const [action, setAction] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);
  const { data: types, status: typesStatus } = useRead<string[]>(endpoint + "/actions");
  const dateInvalide = (d: string) => !!d && Number.isNaN(new Date(d + "T00:00:00").getTime());
  const invalid = (!!from && !!to && from > to) || from.length > 10 || to.length > 10 || dateInvalide(from) || dateInvalide(to);
  const params = new URLSearchParams({ page: String(page), page_size: "10" });
  if (action) params.set("action", action);
  if (actor) params.set("actor_id", actor.id);
  if (from && !invalid) params.set("date_from", new Date(from + "T00:00:00").toISOString());
  if (to && !invalid)
    params.set("date_to", new Date(to + "T23:59:59.999").toISOString().replace(".999Z", ".999999Z"));
  const { data, status } = useRead<Page<Log>>(invalid ? null : endpoint + "?" + params);
  const pages = data ? Math.ceil(data.total / data.page_size) : 0;
  return (
    <>
      <section className="audit-filters">
        <label>
          Action
          <select
            aria-label="Action"
            className="select"
            value={action}
            onChange={(e) => {
              setAction(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Toutes les actions</option>
            {types?.map((code) => (
              <option key={code} value={code}>
                {actions.get(code) ?? code}
              </option>
            ))}
          </select>
        </label>
        <ActorFilter
          value={actor}
          select={(a) => {
            setActor(a);
            setPage(1);
          }}
        />
        <label>
          Du
          <input
            type="date"
            className="input"
            value={from}
            max={to || "9999-12-31"}
            onChange={(e) => {
              setFrom(e.target.value);
              setPage(1);
            }}
          />
        </label>
        <label>
          Au
          <input
            type="date"
            className="input"
            value={to}
            min={from}
            max="9999-12-31"
            onChange={(e) => {
              setTo(e.target.value);
              setPage(1);
            }}
          />
        </label>
        {typesStatus}
      </section>
      {invalid && <p role="alert">La date de début doit précéder ou égaler la date de fin.</p>}
      {status}
      {data &&
        (!data.items.length ? (
          <p role="status">Aucune action ne correspond à ces critères.</p>
        ) : (
          <div className="admin-table audit">
            <table aria-label="Actions sensibles">
              <thead>
                <tr>
                  {["Date et heure", "Acteur", "Action", "Cible", "Résultat"].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.items.map((log) => (
                  <tr key={log.id}>
                    <td>
                      <time dateTime={log.created_at}>{format.format(new Date(log.created_at))}</time>
                    </td>
                    <td>
                      <b>{log.actor_name || (log.actor_id ? "Compte indisponible" : "Système")}</b>
                    </td>
                    <td>{actions.get(log.action) ?? log.action}</td>
                    <td data-label="Cible">{target(log)}</td>
                    <td>{outcome(log.outcome)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      {data && (pages > 1 || data.page > 1) && (
        <nav className="admin-row" aria-label="Pages du journal">
          <button
            className="btn btn--outline btn--sm"
            disabled={data.page <= 1}
            onClick={() => setPage(data.page - 1)}
          >
            Précédent
          </button>
          <span aria-live="polite">
            {data.page} / {pages}
          </span>
          <button
            className="btn btn--outline btn--sm"
            disabled={data.page >= pages}
            onClick={() => setPage(data.page + 1)}
          >
            Suivant
          </button>
        </nav>
      )}
      <small>
        <LockKeyhole size={14} /> Les détails confidentiels ne sont pas affichés dans le journal.
      </small>
    </>
  );
}
export default function Journal() {
  return (
    <AdminPage
      title="Journal des actions sensibles"
      description="Connexions anormales, imports, publications, rôles, archivages, sauvegardes et accès refusés."
    >
      <Audit />
    </AdminPage>
  );
}
