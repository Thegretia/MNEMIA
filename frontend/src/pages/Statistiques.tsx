import { Activity, Archive, BookOpenCheck, Clock3, Download, Users } from "lucide-react";
import type { ReactNode } from "react";
import { AppShell } from "../components/AppShell";
import styles from "./Statistiques.module.css";

const ANNEES = [
  { annee: "2022–2023", total: 34 },
  { annee: "2023–2024", total: 48 },
  { annee: "2024–2025", total: 61 },
  { annee: "2025–2026", total: 78 },
];

const REPARTITION = [
  { label: "Publiés", total: 184, couleur: "publie" },
  { label: "À vérifier", total: 23, couleur: "revue" },
  { label: "Dépubliés", total: 8, couleur: "archive" },
];

export default function Statistiques() {
  const apercu = import.meta.env.DEV;
  const totalAnnee = ANNEES.reduce((n, x) => n + x.total, 0);
  const maxAnnee = Math.max(...ANNEES.map((x) => x.total));

  return (
    <AppShell title="Statistiques">
      <div className={styles.page}>
        <header className={styles.entete}>
          <div><p className={styles.surtitre}>Pilotage</p><h2>Statistiques</h2><p>Vue d’ensemble des archives et de leur traitement.</p></div>
          <button className="btn btn--outline" type="button" disabled aria-describedby="export-indispo"><Download size={17} aria-hidden="true" /> Exporter</button>
        </header>

        {apercu ? (
          <p className={styles.demo} role="status">Aperçu local · tous les chiffres ci-dessous sont fictifs.</p>
        ) : (
          <div className={styles.indisponible} role="status"><Activity size={22} aria-hidden="true" /><div><strong>Statistiques en attente des données serveur</strong><p>Les indicateurs seront calculés à partir des archives réelles une fois le service connecté.</p></div></div>
        )}

        <p id="export-indispo" className={styles.aide}>L’export sera disponible après connexion du service de statistiques.</p>

        <section className={styles.indicateurs} aria-label="Indicateurs clés">
          <Indicateur icon={<BookOpenCheck />} label="Mémoires publiés" valeur={apercu ? "184" : "—"} detail="Consultables dans le catalogue" />
          <Indicateur icon={<Clock3 />} label="À vérifier" valeur={apercu ? "23" : "—"} detail="En attente de revue" />
          <Indicateur icon={<Users />} label="Comptes actifs" valeur={apercu ? "146" : "—"} detail="Tous profils confondus" />
          <Indicateur icon={<Archive />} label="Total indexé" valeur={apercu ? String(totalAnnee) : "—"} detail="Mémoires par promotion" />
        </section>

        {apercu && <div className={styles.grille}>
          <section className={styles.carte} aria-labelledby="annees-titre">
            <div className={styles.carteEntete}><div><h3 id="annees-titre">Dépôts par promotion</h3><p>Évolution du nombre de mémoires archivés</p></div><span className={styles.badge}>4 promotions</span></div>
            <div className={styles.barres} role="img" aria-label="Graphique des dépôts : 34 en 2022–2023, 48 en 2023–2024, 61 en 2024–2025 et 78 en 2025–2026.">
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
