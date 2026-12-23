import { useState, type FormEvent } from "react";
import { Pencil, Plus, X } from "lucide-react";
import { ApiError } from "../../api/client";
import { v1 } from "../../api/v1";
import { Field } from "../../components/Field";
import { Dialogue } from "../../components/fiche/Dialogue";

import { AdminPage } from "./AdminPage";
import { message, useRead } from "./useRead";

type Entry = { id: string; is_active: boolean };
type Program = Entry & { code: string; name: string };
type Year = Entry & { year: number };
type Teacher = Entry & { full_name: string; grade: string | null; email: string | null };
const text = (form: FormData, key: string) => String(form.get(key) ?? "").trim();

function useList<T extends Entry>(resource: "programs" | "teachers" | "years") {
  const path = "/references/" + resource;
  const { data, status, reload } = useRead<T[]>(path + "?include_inactive=true");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  async function save(values: Partial<Omit<T, "id">> | null, id?: string) {
    if (busy) return false;
    setBusy(true);
    setNotice("");
    setError("");
    try {
      await v1(
        path + (id ? "/" + encodeURIComponent(id) : ""),
        values === null ? "DELETE" : id ? "PATCH" : "POST",
        values ?? undefined,
      );
      reload();
      setNotice(values === null ? "Année supprimée." : "Modifications enregistrées.");
      return true;
    } catch (e) {
      setError(
        values === null && e instanceof ApiError && e.status === 409
          ? "Suppression refusée. Une année utilisée par un mémoire peut uniquement être désactivée."
          : message(e),
      );
      return false;
    } finally {
      setBusy(false);
    }
  }
  return {
    data,
    save,
    busy,
    status,
    error: error ? (
      <p role="alert">{error}</p>
    ) : (
      <span className="sr-only" role="status">
        {notice}
      </span>
    ),
    clear: () => setError(""),
  };
}

const add = (
  <>
    <Plus size={17} /> Ajouter
  </>
);
const outline = "btn btn--sm btn--outline";
function Programs() {
  const { data, status, busy, save, error, clear } = useList<Program>("programs");
  const [edit, setEdit] = useState<Program>();
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const values = new FormData(form);
    if (await save({ code: text(values, "code"), name: text(values, "name") }, edit?.id)) {
      form.reset();
      setEdit(undefined);
    }
  }
  return (
    <section>
      <h3>Filières</h3>
      <form key={edit?.id ?? "new"} onSubmit={submit} className="program-form">
        <Field
          label="Code"
          name="code"
          maxLength={40}
          required
          pattern=".*\S.*"
          defaultValue={edit?.code}
          placeholder="Ex. : SDIA"
        />
        <Field
          label="Libellé"
          name="name"
          maxLength={160}
          required
          pattern=".*\S.*"
          defaultValue={edit?.name}
          placeholder="Nom complet de la filière"
        />
        <button className="btn btn--primary" disabled={busy || !data}>
          {edit ? "Enregistrer" : add}
        </button>
        {edit && (
          <button
            type="button"
            className={outline}
            onClick={() => {
              setEdit(undefined);
              clear();
            }}
          >
            Annuler
          </button>
        )}
      </form>
      {error}
      {status}
      {data?.length === 0 ? (
        <p>Aucune filière.</p>
      ) : (
        data && (
          <div className="admin-table">
            <table aria-label="Filières">
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Libellé</th>
                  <th>Active</th>
                  <th aria-label="Édition" />
                </tr>
              </thead>
              <tbody>
                {data.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <b>{p.code}</b>
                    </td>
                    <td>{p.name}</td>
                    <td>
                      <button
                        className="admin-switch"
                        role="switch"
                        aria-label={"Filière " + p.code + " active"}
                        aria-checked={p.is_active}
                        disabled={busy}
                        onClick={() => save({ is_active: !p.is_active }, p.id)}
                      />
                    </td>
                    <td>
                      <button
                        className={outline}
                        disabled={busy}
                        aria-label={"Modifier " + p.code}
                        onClick={(e) => {
                          setEdit(p);
                          clear();
                          const section = e.currentTarget.closest("section");
                          requestAnimationFrame(() => section?.querySelector("input")?.focus());
                        }}
                      >
                        <Pencil size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
    </section>
  );
}

function Years() {
  const { data, status, busy, save, error, clear } = useList<Year>("years");
  const [selected, select] = useState<Year>();
  const [confirmDelete, setConfirmDelete] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    if (await save({ year: Number(new FormData(form).get("year")) })) {
      form.reset();
      select(undefined);
    }
  }
  return (
    <section>
      <h3>Années</h3>
      {status}
      <div className="admin-years">
        {data?.map((y) => (
          <button
            key={y.id}
            disabled={busy}
            aria-expanded={selected?.id === y.id}
            aria-label={"Gérer " + y.year}
            onClick={() => {
              select(selected?.id === y.id ? undefined : y);
              clear();
            }}
          >
            {y.year} {y.is_active ? <X size={14} /> : "· inactive"}
          </button>
        ))}
        {data?.length === 0 && <p>Aucune année.</p>}
      </div>
      {selected && (
        <div className="year-options">
          <b>{selected.year}</b>
          <button
            className={outline}
            disabled={busy}
            onClick={async () => {
              if (await save({ is_active: !selected.is_active }, selected.id)) select(undefined);
            }}
          >
            {selected.is_active ? "Désactiver" : "Réactiver"}
          </button>
          <button className={outline} disabled={busy} onClick={() => setConfirmDelete(true)}>
            Supprimer
          </button>
        </div>
      )}
      <Dialogue ouvert={confirmDelete && !!selected} onFermer={() => setConfirmDelete(false)} titre="Supprimer cette année ?">
        <p>
          Supprimer définitivement l’année {selected?.year} ? Elle ne sera supprimée que si aucun mémoire ne l’utilise.
        </p>
        <div className="year-options">
          <button className={outline} onClick={() => setConfirmDelete(false)}>
            Annuler
          </button>
          <button
            className={outline}
            disabled={busy}
            onClick={async () => {
              if (!selected) return;
              const deleted = await save(null, selected.id);
              setConfirmDelete(false);
              if (deleted) select(undefined);
            }}
          >
            Supprimer définitivement
          </button>
        </div>
      </Dialogue>
      {error}
      <form onSubmit={submit} className="year-form">
        <input
          className="input"
          type="number"
          name="year"
          min={1950}
          max={2100}
          placeholder="2027"
          aria-label="Année de soutenance"
          required
        />
        <button className={outline} disabled={busy || !data}>
          {add}
        </button>
      </form>
    </section>
  );
}

function Teachers() {
  const { data, status, busy, save, error, clear } = useList<Teacher>("teachers");
  const [edit, setEdit] = useState<Teacher | "new">();
  const current = edit === "new" ? undefined : edit;
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    if (
      await save(
        {
          full_name: text(f, "full_name"),
          grade: text(f, "grade") || null,
          email: text(f, "email") || null,
          ...(current ? { is_active: f.has("active") } : {}),
        },
        current?.id,
      )
    )
      setEdit(undefined);
  }
  return (
    <section>
      <div className="admin-row">
        <h3>Enseignants</h3>
        {!edit && (
          <button disabled={!data} className={outline} onClick={() => setEdit("new")}>
            {add}
          </button>
        )}
      </div>
      {edit && (
        <form className="form" key={current?.id ?? "new"} onSubmit={submit}>
          <Field
            label="Nom complet"
            name="full_name"
            required
            pattern=".*\S.*"
            maxLength={180}
            defaultValue={current?.full_name}
          />
          <Field label="Grade" name="grade" maxLength={120} defaultValue={current?.grade ?? ""} />
          <Field label="Adresse électronique" type="email" name="email" defaultValue={current?.email ?? ""} />
          {current && (
            <label>
              <input type="checkbox" name="active" defaultChecked={current.is_active} /> Actif
            </label>
          )}
          <div className="admin-row">
            <button disabled={busy} className="btn btn--sm btn--primary">
              Enregistrer
            </button>
            <button
              type="button"
              className={outline}
              disabled={busy}
              onClick={() => {
                setEdit(undefined);
                clear();
              }}
            >
              Annuler
            </button>
          </div>
        </form>
      )}
      {error}
      {status}
      {data?.length === 0 && <p>Aucun enseignant.</p>}
      {data?.map((t) => (
        <div className="admin-row teacher" key={t.id}>
          <div>
            <b>{t.full_name}</b>
            {!t.is_active && " · inactif"}
            <p>{t.grade}</p>
          </div>
          <button
            disabled={!!edit}
            className={outline}
            aria-label={"Modifier " + t.full_name}
            onClick={() => setEdit(t)}
          >
            <Pencil size={15} />
          </button>
        </div>
      ))}
    </section>
  );
}

export default function References() {
  return (
    <AdminPage
      title="Listes de référence"
      description="Les valeurs proposées dans les formulaires et les filtres."
    >
      <div className="reference-grid">
        <Programs />
        <div>
          <Years />
          <Teachers />
        </div>
      </div>
    </AdminPage>
  );
}
