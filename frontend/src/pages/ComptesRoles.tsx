import { Search, ShieldCheck, UserRoundPlus, UsersRound } from "lucide-react";
import { useMemo, useState } from "react";
import { AppShell } from "../components/AppShell";
import styles from "./ComptesRoles.module.css";

type Role = "Étudiant" | "Enseignant" | "Personnel" | "Administrateur";
type Status = "Actif" | "En attente" | "Désactivé";
type Account = { id: number; name: string; email: string; role: Role; status: Status; date: string };

// Jeu d'exemples visible en développement seulement, sans action persistée.
const EXEMPLES: Account[] = [
  { id: 1, name: "Ngo Bassa Line", email: "line.ngobassa@enspd.cm", role: "Étudiant", status: "Actif", date: "12 oct. 2026" },
  { id: 2, name: "Mbarga Étienne", email: "etienne.mbarga@enspd.cm", role: "Enseignant", status: "Actif", date: "3 sept. 2026" },
  { id: 3, name: "Kamga Sylvie", email: "sylvie.kamga@enspd.cm", role: "Personnel", status: "Actif", date: "28 août 2026" },
  { id: 4, name: "Mabou Nadège", email: "nadege.mabou@enspd.cm", role: "Étudiant", status: "En attente", date: "17 déc. 2026" },
  { id: 5, name: "Ekambi Paul", email: "paul.ekambi@enspd.cm", role: "Enseignant", status: "Actif", date: "14 juin 2026" },
  { id: 6, name: "Tchoumi Armand", email: "armand.tchoumi@enspd.cm", role: "Étudiant", status: "Désactivé", date: "9 mars 2026" },
];

const DROITS: { droit: string; etudiant: boolean; enseignant: boolean; personnel: boolean; admin: boolean }[] = [
  { droit: "Consulter les mémoires publiés", etudiant: true, enseignant: true, personnel: true, admin: true },
  { droit: "Consulter les encadrements", etudiant: false, enseignant: true, personnel: false, admin: false },
  { droit: "Importer et vérifier des fiches", etudiant: false, enseignant: false, personnel: true, admin: true },
  { droit: "Gérer les comptes et les rôles", etudiant: false, enseignant: false, personnel: false, admin: true },
];

export default function ComptesRoles() {
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const apercu = import.meta.env.DEV;
  const accounts = useMemo(() => {
    const q = query.trim().toLocaleLowerCase("fr");
    return (apercu ? EXEMPLES : []).filter((x) =>
      (!q || `${x.name} ${x.email}`.toLocaleLowerCase("fr").includes(q)) && (!role || x.role === role) && (!status || x.status === status),
    );
  }, [apercu, query, role, status]);
  const total = apercu ? EXEMPLES.length : 0;

  return (
    <AppShell title="Comptes et rôles">
      <div className={styles.page}>
        <header className={styles.entete}>
          <div><p className={styles.surtitre}>Administration</p><h2>Comptes et rôles</h2><p>Consultez les comptes et les droits associés à chaque profil.</p></div>
          <button className="btn btn--primary" type="button" disabled aria-describedby="actions-indispo"><UserRoundPlus size={17} aria-hidden="true" /> Créer un compte</button>
        </header>

        {apercu ? (
          <p className={styles.demo} role="status">Aperçu local · comptes fictifs. Les changements ne sont pas enregistrés.</p>
        ) : (
          <div className={styles.indisponible} role="status"><UsersRound size={22} aria-hidden="true" /><div><strong>Comptes en attente du service serveur</strong><p>La consultation et la gestion des comptes seront activées avec l’API d’administration.</p></div></div>
        )}
        <p id="actions-indispo" className={styles.aide}>La création, la validation et les changements de rôle seront activés avec l’API comptes.</p>

        <section className={styles.resume} aria-label="Résumé des comptes">
          <div><span>Total des comptes</span><strong>{apercu ? total : "—"}</strong></div>
          <div><span>En attente</span><strong>{apercu ? EXEMPLES.filter((x) => x.status === "En attente").length : "—"}</strong></div>
          <div><span>Actifs</span><strong>{apercu ? EXEMPLES.filter((x) => x.status === "Actif").length : "—"}</strong></div>
        </section>

        <section className={styles.liste} aria-labelledby="liste-comptes">
          <div className={styles.listeEntete}><div><h3 id="liste-comptes">Comptes utilisateurs</h3><p>{accounts.length} résultat{accounts.length > 1 ? "s" : ""}</p></div><ShieldCheck size={21} aria-hidden="true" /></div>
          <div className={styles.filtres}>
            <label className={styles.recherche}><Search size={18} aria-hidden="true" /><span className="sr-only">Rechercher un nom ou une adresse</span><input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Nom ou adresse électronique" /></label>
            <label className="sr-only" htmlFor="filtre-role">Filtrer par rôle</label>
            <select id="filtre-role" value={role} onChange={(e) => setRole(e.target.value)}><option value="">Tous les rôles</option>{["Étudiant", "Enseignant", "Personnel", "Administrateur"].map((x) => <option key={x}>{x}</option>)}</select>
            <label className="sr-only" htmlFor="filtre-statut">Filtrer par statut</label>
            <select id="filtre-statut" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">Tous les statuts</option>{["Actif", "En attente", "Désactivé"].map((x) => <option key={x}>{x}</option>)}</select>
          </div>
          {accounts.length ? (
            <div className={styles.tableWrap}><table><thead><tr><th>Nom</th><th>Rôle</th><th>Statut</th><th>Inscription</th></tr></thead><tbody>
              {accounts.map((x) => <tr key={x.id}><td><strong>{x.name}</strong><span>{x.email}</span></td><td><span className={styles.role}>{x.role}</span></td><td><span className={`${styles.statut} ${x.status === "Actif" ? styles.actif : x.status === "En attente" ? styles.attente : styles.inactif}`}>{x.status}</span></td><td>{x.date}</td></tr>)}
            </tbody></table></div>
          ) : <p className={styles.vide}>{query || role || status ? "Aucun compte ne correspond à ces filtres." : "Aucun compte à afficher."}</p>}
        </section>

        <section className={styles.liste} aria-labelledby="matrice-droits">
          <div className={styles.listeEntete}><div><h3 id="matrice-droits">Droits par rôle</h3><p>Résumé des accès prévus dans MNEMIA</p></div></div>
          <div className={styles.tableWrap}><table className={styles.matrice}><thead><tr><th>Accès</th><th>Étudiant</th><th>Enseignant</th><th>Personnel</th><th>Admin.</th></tr></thead><tbody>
            {DROITS.map((x) => <tr key={x.droit}><th scope="row">{x.droit}</th>{[x.etudiant, x.enseignant, x.personnel, x.admin].map((autorise, i) => <td key={i}><span className={autorise ? styles.oui : styles.non}>{autorise ? "Oui" : "—"}</span></td>)}</tr>)}
          </tbody></table></div>
        </section>
      </div>
    </AppShell>
  );
}
