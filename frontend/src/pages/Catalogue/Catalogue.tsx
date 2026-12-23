import { useEffect, useState } from "react";
import { BookOpen, ScanSearch, Search, SlidersHorizontal, X } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { AppShell } from "../../components/AppShell";
import { catalogueApi, messageCatalogue, type Notice, type ReferencesCatalogue } from "../../api/catalogue";
import RechercheParPage from "../RechercheParPage/RechercheParPage";
import styles from "./Catalogue.module.css";

export default function Catalogue() {
  const [searchParams, setSearchParams] = useSearchParams();
  const mode = searchParams.get("mode") === "page" ? "page" : "texte";
  const [requete, setRequete] = useState("");
  const [annee, setAnnee] = useState("");
  const [filiere, setFiliere] = useState("");
  const [critere, setCritere] = useState("");
  const [references, setReferences] = useState<ReferencesCatalogue>({ filieres: [], annees: [] });
  const [etat, setEtat] = useState<{ cle: string; items: Notice[]; total: number; erreur: string | null } | null>(null);
  const cle = `${critere}|${annee}|${filiere}`;
  const charge = !etat || etat.cle !== cle;
  const notices = etat?.items ?? [];
  const total = etat?.total ?? 0;
  const annees = references.annees;
  const filieres = references.filieres;

  // La saisie n'interroge le serveur qu'après une courte pause.
  useEffect(() => {
    const minuterie = setTimeout(() => setCritere(requete.trim()), 300);
    return () => clearTimeout(minuterie);
  }, [requete]);

  useEffect(() => {
    catalogueApi.references().then(setReferences).catch(() => { /* les listes de filtres restent vides */ });
  }, []);

  useEffect(() => {
    if (mode !== "texte") return undefined;
    let actif = true;
    const controleur = new AbortController();
    catalogueApi.rechercher({ q: critere, annee, filiere }, controleur.signal)
      .then((r) => actif && setEtat({ cle, items: r.items, total: r.total, erreur: null }))
      .catch((err) => actif && setEtat({ cle, items: [], total: 0, erreur: messageCatalogue(err) }));
    // Une frappe plus récente annule la requête précédente au lieu de la laisser finir pour rien.
    return () => { actif = false; controleur.abort(); };
  }, [mode, critere, annee, filiere, cle]);

  const filtresActifs = Boolean(requete || annee || filiere);

  function effacer() {
    setRequete("");
    setCritere("");
    setAnnee("");
    setFiliere("");
  }

  return (
    <AppShell title="Catalogue">
      <div className={styles.page}>
        <header className={styles.entete}>
          <div>
            <p className={styles.surtitre}>Archives académiques</p>
            <h2>Catalogue des mémoires</h2>
            <p className={styles.intro}>Parcourez les travaux publiés et retrouvez rapidement un sujet.</p>
          </div>
        </header>

        <div className={styles.modes} role="tablist" aria-label="Mode de recherche du catalogue">
          <button type="button" role="tab" aria-selected={mode === "texte"} className={mode === "texte" ? styles.modeActif : styles.mode} onClick={() => setSearchParams({})}>
            <Search size={17} aria-hidden="true" /> Par mots-clés
          </button>
          <button type="button" role="tab" aria-selected={mode === "page"} className={mode === "page" ? styles.modeActif : styles.mode} onClick={() => setSearchParams({ mode: "page" })}>
            <ScanSearch size={17} aria-hidden="true" /> À partir d’une page
          </button>
        </div>

        {mode === "page" ? <div role="tabpanel"><RechercheParPage embedded /></div> : <>

        {etat?.erreur && (
          <div className={styles.indisponible} role="alert">
            <BookOpen size={22} aria-hidden="true" />
            <div><strong>Catalogue indisponible</strong><p>{etat.erreur}</p></div>
          </div>
        )}

        <section className={styles.recherche} aria-label="Rechercher dans le catalogue">
          <label className={styles.champRecherche}>
            <Search size={19} aria-hidden="true" />
            <span className="sr-only">Sujet, auteur, encadrant ou mot-clé</span>
            <input type="search" value={requete} onChange={(e) => setRequete(e.target.value)} placeholder="Sujet, auteur, encadrant ou mot-clé" />
          </label>
          <label className={styles.filtre}>Année
            <select value={annee} onChange={(e) => setAnnee(e.target.value)}><option value="">Tout</option>{annees.map((x) => <option key={x}>{x}</option>)}</select>
          </label>
          <label className={styles.filtre}>Filière
            <select value={filiere} onChange={(e) => setFiliere(e.target.value)}><option value="">Tout</option>{filieres.map((f) => <option key={f.code} value={f.code}>{f.libelle}</option>)}</select>
          </label>
          {filtresActifs && <button type="button" className={styles.effacer} onClick={effacer}><X size={16} aria-hidden="true" /> Effacer</button>}
        </section>

        <div className={styles.resultatsEntete}>
          <p aria-live="polite"><strong>{charge ? "…" : notices.length}</strong> {notices.length > 1 ? "mémoires" : "mémoire"} affiché{notices.length > 1 ? "s" : ""}{!charge && total > notices.length ? ` sur ${total}` : ""}</p>
          <span><SlidersHorizontal size={16} aria-hidden="true" /> Année décroissante</span>
        </div>

        {charge ? (
          <div className={styles.vide} role="status"><BookOpen size={25} aria-hidden="true" /><p>Chargement du catalogue…</p></div>
        ) : notices.length ? (
          <div className={styles.liste}>
            {notices.map((m) => (
              <article className={styles.carte} key={m.id}>
                <div className={styles.carteEntete}><span>{m.filiere}</span><time dateTime={String(m.annee ?? "")}>{m.annee ?? "Année inconnue"}</time></div>
                <h3><Link to={`/memoires/${m.id}`} state={{ retour: "/catalogue" }}>{m.theme}</Link></h3>
                <p className={styles.personnes}><strong>Auteur{m.auteurs.length > 1 ? "s" : ""}</strong> · {m.auteurs.join(", ") || "Non renseigné"}<br /><strong>Encadrement</strong> · {m.encadrants.join(", ") || "Non renseigné"}</p>
                <p className={styles.resume}>{m.resume}</p>
                <div className={styles.piedCarte}>
                  {m.motsCles.length > 0 ? <ul className={styles.motsCles} aria-label="Mots-clés">{m.motsCles.map((x) => <li key={x}>{x}</li>)}</ul> : <span />}
                  <Link to={`/memoires/${m.id}`} state={{ retour: "/catalogue" }} className={styles.ouvrir}>Consulter la fiche <span aria-hidden="true">→</span></Link>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className={styles.vide}>
            <BookOpen size={25} aria-hidden="true" />
            <h3>{etat?.erreur ? "Résultats indisponibles" : filtresActifs ? "Aucun résultat pour ces critères" : "Aucun mémoire à afficher"}</h3>
            <p>{etat?.erreur ? "Réessayez dans un instant." : filtresActifs ? "Essayez d'autres mots ou retirez un filtre." : "Aucun mémoire publié pour le moment."}</p>
            {filtresActifs && <button type="button" className="btn btn--outline" onClick={effacer}>Effacer les filtres</button>}
          </div>
        )}
        </>}
      </div>
    </AppShell>
  );
}
