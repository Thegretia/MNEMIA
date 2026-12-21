import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { isNotImplemented } from "../api/serverFeatures";
import { supervisionsApi, type SupervisedThesis } from "../api/supervisions";
import { AppShell } from "../components/AppShell";
import { IconDownload, IconGrad, IconRefresh } from "../components/Icon";
import { StatusAlert } from "../components/StatusAlert";
import { ThesisCard } from "../components/supervisions/ThesisCard";
import { YearFilter, type YearChoice } from "../components/supervisions/YearFilter";
import { useToast } from "../components/Toast";
import { downloadCsv, toCsv, type CsvColumn } from "../utils/csv";
import { availableYears, countLabel, filterByYear, groupByYear, NO_YEAR_LABEL } from "../utils/supervisions";
import "../styles/supervisions.css";

type State =
  | { status: "loading" }
  | { status: "unavailable"; message: string }
  | { status: "error"; message: string }
  | { status: "ready"; items: SupervisedThesis[] };

const NO_ITEMS: SupervisedThesis[] = [];

const CSV_COLUMNS: CsvColumn<SupervisedThesis>[] = [
  { header: "Année", value: (t) => t.annee ?? NO_YEAR_LABEL },
  { header: "Thème", value: (t) => t.theme },
  { header: "Auteur(s)", value: (t) => t.auteurs.join(", ") },
  { header: "Filière", value: (t) => t.filiere?.code ?? "" },
];

/** Interface 12 : « Mes encadrements » (rôle Enseignant, protégé par RequireRole dans App.tsx). */
export default function Supervisions() {
  const toast = useToast();
  const [state, setState] = useState<State>({ status: "loading" });
  const [year, setYear] = useState<YearChoice>("toutes");

  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    supervisionsApi.list()
      .then((items) => alive && setState({ status: "ready", items }))
      .catch((err) => alive && setState(isNotImplemented(err)
        ? { status: "unavailable", message: "La liste de vos encadrements n'est pas encore fournie par le serveur. Elle s'affichera ici dès que le service sera disponible." }
        : { status: "error", message: err instanceof ApiError ? err.message : "Impossible de charger vos encadrements." }));
    return () => { alive = false; };
  }, [attempt]);

  const retry = () => { setState({ status: "loading" }); setAttempt((n) => n + 1); };

  const items = useMemo(() => (state.status === "ready" ? state.items : NO_ITEMS), [state]);
  const years = useMemo(() => availableYears(items), [items]);
  // Si l'année choisie n'existe plus (rechargement), on revient à « Toutes ».
  const effectiveYear: YearChoice = year !== "toutes" && !years.includes(year) ? "toutes" : year;
  const groups = useMemo(() => groupByYear(filterByYear(items, effectiveYear)), [items, effectiveYear]);
  const shown = groups.flatMap((g) => g.items);

  function exportCsv() {
    if (!shown.length) return;
    // Exporte exactement les lignes affichées (même filtre, même ordre), reçues du serveur pour cet enseignant.
    const suffix = effectiveYear === "toutes" ? "toutes-annees" : String(effectiveYear);
    downloadCsv(`mes-encadrements-${suffix}.csv`, toCsv(shown, CSV_COLUMNS));
    toast(`Export CSV : ${countLabel(shown.length)}.`);
  }

  return (
    <AppShell title="Mes encadrements">
      <h2 className="page-title">Mes encadrements</h2>
      <p className="page-lead">Les mémoires publiés que vous avez encadrés, par année.</p>

      <button type="button" className="btn btn--outline sup-export" onClick={exportCsv} disabled={!shown.length}>
        <IconDownload size={20} aria-hidden /> Exporter (CSV)
      </button>

      {state.status === "loading" && (
        <div className="list" aria-busy="true">
          <span className="sr-only" role="status">Chargement des encadrements…</span>
          <div className="skeleton sup-skeleton" /><div className="skeleton sup-skeleton" />
        </div>
      )}

      {state.status === "unavailable" && (
        <div className="empty sup-state">
          <div className="sup-state__icon"><IconGrad size={28} aria-hidden /></div>
          <h3>Fonction non disponible côté serveur</h3>
          <p>{state.message}</p>
        </div>
      )}

      {state.status === "error" && (
        <div className="stack sup-gap">
          <StatusAlert kind="error">{state.message}</StatusAlert>
          <button type="button" className="btn btn--outline btn--fit" onClick={retry}><IconRefresh size={18} aria-hidden /> Réessayer</button>
        </div>
      )}

      {state.status === "ready" && items.length === 0 && (
        <div className="empty sup-state">
          <div className="sup-state__icon"><IconGrad size={28} aria-hidden /></div>
          <h3>Aucun encadrement pour le moment</h3>
          <p>Aucun mémoire publié ne vous est rattaché comme encadrant.</p>
        </div>
      )}

      {state.status === "ready" && items.length > 0 && (
        <>
          <YearFilter years={years} value={effectiveYear} onChange={setYear} />
          <p className="sr-only" role="status">{countLabel(shown.length)} affiché{shown.length > 1 ? "s" : ""}.</p>
          {groups.length === 0 ? (
            <div className="empty sup-state"><h3>Aucun mémoire pour cette année</h3></div>
          ) : groups.map((g) => (
            <section key={String(g.key)} className="sup-group" aria-labelledby={`annee-${g.key}`}>
              <h3 id={`annee-${g.key}`} className="sup-group__head">
                <span className="sup-group__year">{g.label}</span>
                <span className="sup-group__count">{countLabel(g.items.length)}</span>
              </h3>
              <ul className="sup-list">
                {g.items.map((t) => <li key={String(t.id)}><ThesisCard thesis={t} /></li>)}
              </ul>
            </section>
          ))}
        </>
      )}
    </AppShell>
  );
}
