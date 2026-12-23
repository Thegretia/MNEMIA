import { useMemo, useState } from "react";
import { BookOpen, ScanSearch, Search, SlidersHorizontal, X } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { AppShell } from "../../components/AppShell";
import RechercheParPage from "../RechercheParPage/RechercheParPage";
import styles from "./Catalogue.module.css";

type Notice = { id: number; theme: string; auteurs: string[]; encadrants: string[]; annee: number; filiere: string; resume: string; motsCles: string[] };

// Exemples de conception visibles en développement uniquement. Ils ne sont pas des archives réelles.
const EXEMPLES: Notice[] = [
  { id: 101, theme: "Classification automatique des pages de garde par réseaux convolutifs légers", auteurs: ["Ngo Bassa Line"], encadrants: ["Pr. Mbarga Étienne"], annee: 2026, filiere: "SDIA", resume: "Une chaîne de classification combinant MobileNetV3 et un réseau récurrent pour identifier les pages de garde de mémoires.", motsCles: ["CNN", "GRU", "classification"] },
  { id: 102, theme: "Recherche sémantique dans un corpus de mémoires universitaires", auteurs: ["Mabou Nadège", "Tchoumi Armand"], encadrants: ["Dr. Ekambi Paul"], annee: 2025, filiere: "SDIA", resume: "Indexation de passages et comparaison de méthodes lexicales et vectorielles pour retrouver des travaux pertinents.", motsCles: ["recherche", "embeddings", "RAG"] },
  { id: 103, theme: "Détection des défauts sur les routes à partir d'images mobiles", auteurs: ["Fotsing Mireille"], encadrants: ["Dr. Ngassa Hélène"], annee: 2025, filiere: "Génie logiciel", resume: "Conception d'un outil de signalement et d'analyse des dégradations routières à partir d'images géolocalisées.", motsCles: ["vision", "détection", "mobile"] },
  { id: 104, theme: "Prévision de la consommation électrique par réseaux récurrents", auteurs: ["Mouafo Kevin"], encadrants: ["Pr. Mbarga Étienne", "Dr. Ekambi Paul"], annee: 2024, filiere: "SDIA", resume: "Modélisation de séries temporelles avec LSTM et GRU, comparée à des méthodes statistiques classiques.", motsCles: ["RNN", "LSTM", "énergie"] },
  { id: 105, theme: "Plateforme de suivi des stocks pour une pharmacie hospitalière", auteurs: ["Bilong Marc"], encadrants: ["Dr. Nkoulou Samuel"], annee: 2024, filiere: "Génie logiciel", resume: "Suivi des entrées, sorties et dates de péremption pour faciliter la gestion quotidienne des stocks médicaux.", motsCles: ["application", "santé", "gestion"] },
  { id: 106, theme: "Analyse des performances d'un réseau de capteurs sans fil", auteurs: ["Djoumessi Raoul"], encadrants: ["Dr. Ngassa Hélène"], annee: 2023, filiere: "Réseaux et télécoms", resume: "Évaluation de protocoles de routage économes en énergie sur plusieurs topologies de capteurs.", motsCles: ["IoT", "réseau", "routage"] },
];

const normaliser = (texte: string) => texte.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("fr");

export default function Catalogue() {
  const [searchParams, setSearchParams] = useSearchParams();
  const mode = searchParams.get("mode") === "page" ? "page" : "texte";
  const [requete, setRequete] = useState("");
  const [annee, setAnnee] = useState("");
  const [filiere, setFiliere] = useState("");
  const apercu = import.meta.env.DEV;
  const notices = useMemo(() => {
    if (!apercu) return [];
    const q = normaliser(requete.trim());
    return EXEMPLES.filter((n) => {
      const texte = normaliser([n.theme, n.resume, n.filiere, ...n.auteurs, ...n.encadrants, ...n.motsCles].join(" "));
      return (!q || texte.includes(q)) && (!annee || n.annee === Number(annee)) && (!filiere || n.filiere === filiere);
    });
  }, [apercu, requete, annee, filiere]);
  const referencesDemo = apercu ? EXEMPLES : [];
  const annees = [...new Set(referencesDemo.map((m) => m.annee))].sort((a, b) => b - a);
  const filieres = [...new Set(referencesDemo.map((m) => m.filiere))].sort();
  const filtresActifs = Boolean(requete || annee || filiere);

  function effacer() {
    setRequete("");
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

        {apercu ? (
          <p className={styles.demo} role="status">Aperçu local · les exemples affichés sont fictifs et ne proviennent pas du serveur.</p>
        ) : (
          <div className={styles.indisponible} role="status">
            <BookOpen size={22} aria-hidden="true" />
            <div><strong>Catalogue en attente des données serveur</strong><p>La recherche et les résultats réels seront activés avec le service de consultation.</p></div>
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
            <select value={filiere} onChange={(e) => setFiliere(e.target.value)}><option value="">Tout</option>{filieres.map((x) => <option key={x}>{x}</option>)}</select>
          </label>
          {filtresActifs && <button type="button" className={styles.effacer} onClick={effacer}><X size={16} aria-hidden="true" /> Effacer</button>}
        </section>

        <div className={styles.resultatsEntete}>
          <p aria-live="polite"><strong>{notices.length}</strong> {notices.length > 1 ? "mémoires" : "mémoire"} affiché{notices.length > 1 ? "s" : ""}</p>
          <span><SlidersHorizontal size={16} aria-hidden="true" /> Année décroissante</span>
        </div>

        {notices.length ? (
          <div className={styles.liste}>
            {notices.map((m) => (
              <article className={styles.carte} key={m.id}>
                <div className={styles.carteEntete}><span>{m.filiere}</span><time dateTime={String(m.annee)}>{m.annee}</time></div>
                <h3><Link to={`/memoires/${m.id}`}>{m.theme}</Link></h3>
                <p className={styles.personnes}><strong>Auteur{m.auteurs.length > 1 ? "s" : ""}</strong> · {m.auteurs.join(", ")}<br /><strong>Encadrement</strong> · {m.encadrants.join(", ")}</p>
                <p className={styles.resume}>{m.resume}</p>
                <div className={styles.piedCarte}>
                  <ul className={styles.motsCles} aria-label="Mots-clés">{m.motsCles.map((x) => <li key={x}>{x}</li>)}</ul>
                  <Link to={`/memoires/${m.id}`} className={styles.ouvrir}>Consulter la fiche <span aria-hidden="true">→</span></Link>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className={styles.vide}>
            <BookOpen size={25} aria-hidden="true" />
            <h3>{filtresActifs ? "Aucun résultat pour ces critères" : "Aucun mémoire à afficher"}</h3>
            <p>{filtresActifs ? "Essayez d'autres mots ou retirez un filtre." : "Les mémoires publiés apparaîtront ici lorsque le catalogue sera connecté."}</p>
            {filtresActifs && <button type="button" className="btn btn--outline" onClick={effacer}>Effacer les filtres</button>}
          </div>
        )}
        </>}
      </div>
    </AppShell>
  );
}
