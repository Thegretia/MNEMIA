import { Activity, Archive, BookOpenCheck, Clock3, Download, Users } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../api/client";
import { statsApi, type Statistiques as Stats } from "../api/stats";
import { AppShell } from "../components/AppShell";
import styles from "./Statistiques.module.css";

export default function Statistiques() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    statsApi.apercu().then(setStats).catch((err) => setErreur(err instanceof ApiError ? err.message : "Les statistiques n'ont pas pu être chargées."));
  }, []);

  const ANNEES = stats?.parAnnee ?? [];
  const REPARTITION = stats ? [
    { label: "Publiés", total: stats.publies, couleur: "publie" },
    { label: "À vérifier", total: stats.aVerifier, couleur: "revue" },
    { label: "Dépubliés", total: stats.depublies, couleur: "archive" },
    { label: "Archivés", total: stats.archives, couleur: "archive" },
  ] : [];
  const maxAnnee = Math.max(1, ...ANNEES.map((x) => x.total));
  const nombre = (n: number | undefined) => (n === undefined ? "—" : String(n));

  return (
    <AppShell title="Statistiques">
      <div className={styles.page}>
        <header className={styles.entete}>
          <div><p className={styles.surtitre}>Pilotage</p><h2>Statistiques</h2><p>Vue d’ensemble des archives et de leur traitement.</p></div>
          <button className="btn btn--outline" type="button" disabled aria-describedby="export-indispo"><Download size={17} aria-hidden="true" /> Exporter</button>
        </header>

        {erreur && (
          <div className={styles.indisponible} role="alert"><Activity size={22} aria-hidden="true" /><div><strong>Statistiques indisponibles</strong><p>{erreur}</p></div></div>
        )}

        <p id="export-indispo" className={styles.aide}>L’export sera disponible après connexion du service de statistiques.</p>

        <section className={styles.indicateurs} aria-label="Indicateurs clés">
          <Indicateur icon={<BookOpenCheck />} label="Mémoires publiés" valeur={nombre(stats?.publies)} detail="Consultables dans le catalogue" />
          <Indicateur icon={<Clock3 />} label="À vérifier" valeur={nombre(stats?.aVerifier)} detail="En attente de revue" />
          <Indicateur icon={<Users />} label="Comptes actifs" valeur={nombre(stats?.comptesActifs)} detail="Tous profils confondus" />
          <Indicateur icon={<Archive />} label="Total indexé" valeur={nombre(stats?.total)} detail="Toutes fiches confondues" />
        </section>

        {stats && <div className={styles.grille}>
          <section className={styles.carte} aria-labelledby="annees-titre">
            <div className={styles.carteEntete}><div><h3 id="annees-titre">Dépôts par année</h3><p>Évolution du nombre de mémoires archivés</p></div><span className={styles.badge}>{ANNEES.length} {ANNEES.length > 1 ? "années" : "année"}</span></div>
            <div className={styles.barres} role="img" aria-label={`Graphique des dépôts : ${ANNEES.map((x) => `${x.total} en ${x.annee}`).join(", ") || "aucune fiche"}.`}>
              {ANNEES.length === 0 && <p className={styles.aide}>Aucune fiche enregistrée pour le moment.</p>}
              {ANNEES.map((x) => <div className={styles.ligneBarre} key={x.annee}><span>{x.annee}</span><div className={styles.piste}><div className={styles.remplissage} style={{ width: `${x.total / maxAnnee * 100}%` }} /></div><strong>{x.total}</strong></div>)}
            </div>
          </section>

          <section className={styles.carte} aria-labelledby="statuts-titre">
            <div className={styles.carteEntete}><div><h3 id="statuts-titre">État des fiches</h3><p>Répartition du fonds actuel</p></div></div>
            <ul className={styles.repartition}>
              {REPARTITION.map((x) => <li key={x.label}><span className={`${styles.point} ${styles[x.couleur]}`} /><span>{x.label}</span><strong>{x.total}</strong></li>)}
            </ul>
            <p className={styles.note}>Les mémoires confidentiels et sous embargo ne sont pas comptés comme consultables.</p>
          </section>
        </div>}
      </div>
    </AppShell>
  );
}

function Indicateur({ icon, label, valeur, detail }: { icon: ReactNode; label: string; valeur: string; detail: string }) {
  return <article className={styles.indicateur}><span className={styles.icone} aria-hidden="true">{icon}</span><p>{label}</p><strong>{valeur}</strong><small>{detail}</small></article>;
}
