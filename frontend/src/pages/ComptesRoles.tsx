import { Search, ShieldCheck, UserRoundPlus, UsersRound } from "lucide-react";
import { useEffect, useState } from "react";
import { comptesApi, type Account, type ActionCompte, type NouveauPersonnel, type Role } from "../api/comptesAdmin";
import { ApiError } from "../api/client";
import { statsApi, type Statistiques } from "../api/stats";
import { AppShell } from "../components/AppShell";
import { Dialogue } from "../components/fiche/Dialogue";
import { passwordProblem } from "../utils/passwordRules";
import styles from "./ComptesRoles.module.css";

const ROLES: Role[] = ["Étudiant", "Enseignant", "Personnel", "Administrateur"];
const VIDE: NouveauPersonnel = { full_name: "", email: "", password: "", grade: "", role: "Personnel" };

const DROITS: { droit: string; etudiant: boolean; enseignant: boolean; personnel: boolean; admin: boolean }[] = [
  { droit: "Consulter les mémoires publiés", etudiant: true, enseignant: true, personnel: true, admin: true },
  { droit: "Consulter les encadrements", etudiant: false, enseignant: true, personnel: false, admin: false },
  { droit: "Importer et vérifier des fiches", etudiant: false, enseignant: false, personnel: true, admin: true },
  { droit: "Gérer les comptes et les rôles", etudiant: false, enseignant: false, personnel: false, admin: true },
];

const LIBELLES: Record<ActionCompte, { bouton: string; fait: string }> = {
  validate: { bouton: "Valider", fait: "Compte validé" },
  reject: { bouton: "Refuser", fait: "Inscription refusée" },
  deactivate: { bouton: "Désactiver", fait: "Compte désactivé" },
  reactivate: { bouton: "Réactiver", fait: "Compte réactivé" },
  unlock: { bouton: "Débloquer", fait: "Compte débloqué" },
};

export default function ComptesRoles() {
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [critere, setCritere] = useState("");
  const [stats, setStats] = useState<Statistiques | null>(null);
  const [etat, setEtat] = useState<{ cle: string; items: Account[]; total: number; erreur: string | null } | null>(null);
  const [version, setVersion] = useState(0);
  const [occupe, setOccupe] = useState(false);
  const [retour, setRetour] = useState<{ ok: boolean; texte: string } | null>(null);
  const [aConfirmer, setAConfirmer] = useState<{ compte: Account; action: ActionCompte } | null>(null);
  const [aChanger, setAChanger] = useState<{ compte: Account; role: Role } | null>(null);
  const [creation, setCreation] = useState<NouveauPersonnel | null>(null);
  const [erreurCreation, setErreurCreation] = useState<string | null>(null);
  const cle = `${critere}|${role}|${status}|${version}`;
  const charge = !etat || etat.cle !== cle;
  const accounts = etat?.items ?? [];
  const total = etat?.total ?? 0;
  const nombre = (n: number | undefined) => (n === undefined ? "—" : n);

  // La saisie n'interroge le serveur qu'après une courte pause.
  useEffect(() => {
    const minuterie = setTimeout(() => setCritere(query.trim()), 300);
    return () => clearTimeout(minuterie);
  }, [query]);

  // Les trois totaux du résumé portent sur tous les comptes, quels que soient les filtres.
  useEffect(() => {
    statsApi.apercu().then(setStats).catch(() => { /* le résumé reste à « — » */ });
  }, []);

  useEffect(() => {
    let actif = true;
    comptesApi.lister({ q: critere, role, status })
      .then((r) => actif && setEtat({ cle, items: r.items, total: r.total, erreur: null }))
      .catch((err) => actif && setEtat({ cle, items: [], total: 0, erreur: err instanceof ApiError ? err.message : "Les comptes n'ont pas pu être chargés." }));
    return () => { actif = false; };
  }, [critere, role, status, cle]);

  async function agir(compte: Account, action: ActionCompte) {
    if (occupe) return;
    setOccupe(true);
    setRetour(null);
    try {
      await comptesApi.agir(compte.id, action);
      setRetour({ ok: true, texte: `${LIBELLES[action].fait} : ${compte.name}.` });
      setVersion((v) => v + 1);
      statsApi.apercu().then(setStats).catch(() => { /* le résumé garde ses anciennes valeurs */ });
    } catch (err) {
      setRetour({ ok: false, texte: err instanceof ApiError ? err.message : "L’action n’a pas pu être effectuée. Réessayez dans un instant." });
    } finally {
      setOccupe(false);
      setAConfirmer(null);
    }
  }

  // Création et changement de rôle : même cycle que les autres actions (occupé, message, rechargement).
  async function executer(travail: () => Promise<unknown>, succes: string, enErreur?: (m: string) => void) {
    if (occupe) return false;
    setOccupe(true);
    setRetour(null);
    try {
      await travail();
      setRetour({ ok: true, texte: succes });
      setVersion((v) => v + 1);
      statsApi.apercu().then(setStats).catch(() => { /* le résumé garde ses anciennes valeurs */ });
      return true;
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "L’action n’a pas pu être effectuée. Réessayez dans un instant.";
      if (enErreur) enErreur(message); else setRetour({ ok: false, texte: message });
      return false;
    } finally {
      setOccupe(false);
    }
  }

  async function creer() {
    if (!creation) return;
    const probleme = !creation.full_name.trim() ? "Saisissez le nom complet." : !creation.email.includes("@") ? "Saisissez une adresse électronique valide." : passwordProblem(creation.password, creation.email);
    if (probleme) { setErreurCreation(probleme); return; }
    const donnees = { ...creation, full_name: creation.full_name.trim(), email: creation.email.trim(), grade: creation.grade.trim() };
    if (await executer(() => comptesApi.creerPersonnel(donnees), `Compte créé : ${donnees.full_name}.`, setErreurCreation)) setCreation(null);
  }

  async function changerRole() {
    if (!aChanger) return;
    const { compte, role: nouveau } = aChanger;
    await executer(() => comptesApi.changerRole(compte, nouveau), `Rôle de ${compte.name} : ${nouveau}.`);
    setAChanger(null);
  }

  // Refuser et désactiver coupent l'accès d'une personne : une confirmation avant d'agir.
  const demander = (compte: Account, action: ActionCompte) =>
    action === "reject" || action === "deactivate" ? setAConfirmer({ compte, action }) : void agir(compte, action);
  const actionsDe = (x: Account): ActionCompte[] =>
    x.status === "En attente" ? ["validate", "reject"] : x.status === "Actif" ? ["deactivate"] : ["reactivate"];

  return (
    <AppShell title="Comptes et rôles">
      <div className={styles.page}>
        <header className={styles.entete}>
          <div><p className={styles.surtitre}>Administration</p><h2>Comptes et rôles</h2><p>Consultez les comptes et les droits associés à chaque profil.</p></div>
          <button className="btn btn--primary" type="button" disabled={occupe} onClick={() => { setErreurCreation(null); setCreation(VIDE); }}><UserRoundPlus size={17} aria-hidden="true" /> Créer un compte</button>
        </header>

        {etat?.erreur && (
          <div className={styles.indisponible} role="alert"><UsersRound size={22} aria-hidden="true" /><div><strong>Comptes indisponibles</strong><p>{etat.erreur}</p></div></div>
        )}
        <p className={styles.aide}>Créez un compte du personnel, changez le rôle d’un compte, validez, refusez, désactivez ou réactivez-le.</p>
        {retour && <p className={retour.ok ? styles.aide : styles.indisponible} role={retour.ok ? "status" : "alert"}>{retour.texte}</p>}

        <section className={styles.resume} aria-label="Résumé des comptes">
          <div><span>Total des comptes</span><strong>{nombre(stats?.comptes)}</strong></div>
          <div><span>En attente</span><strong>{nombre(stats?.comptesEnAttente)}</strong></div>
          <div><span>Actifs</span><strong>{nombre(stats?.comptesActifs)}</strong></div>
        </section>

        <section className={styles.liste} aria-labelledby="liste-comptes">
          <div className={styles.listeEntete}><div><h3 id="liste-comptes">Comptes utilisateurs</h3><p>{charge ? "Chargement…" : `${total} résultat${total > 1 ? "s" : ""}${total > accounts.length ? ` · ${accounts.length} affichés` : ""}`}</p></div><ShieldCheck size={21} aria-hidden="true" /></div>
          <div className={styles.filtres}>
            <label className={styles.recherche}><Search size={18} aria-hidden="true" /><span className="sr-only">Rechercher un nom ou une adresse</span><input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Nom ou adresse électronique" /></label>
            <label className="sr-only" htmlFor="filtre-role">Filtrer par rôle</label>
            <select id="filtre-role" value={role} onChange={(e) => setRole(e.target.value)}><option value="">Tous les rôles</option>{["Étudiant", "Enseignant", "Personnel", "Administrateur"].map((x) => <option key={x}>{x}</option>)}</select>
            <label className="sr-only" htmlFor="filtre-statut">Filtrer par statut</label>
            <select id="filtre-statut" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">Tous les statuts</option>{["Actif", "En attente", "Désactivé"].map((x) => <option key={x}>{x}</option>)}</select>
          </div>
          {charge ? <p className={styles.vide} role="status">Chargement des comptes…</p> : accounts.length ? (
            <div className={styles.tableWrap}><table><thead><tr><th>Nom</th><th>Rôle</th><th>Statut</th><th>Inscription</th><th>Actions</th></tr></thead><tbody>
              {accounts.map((x) => <tr key={x.id}><td><strong>{x.name}</strong><span>{x.email}</span></td><td><label className="sr-only" htmlFor={`role-${x.id}`}>Rôle de {x.name}</label><select id={`role-${x.id}`} className={styles.role} value={x.role} disabled={occupe} onChange={(e) => setAChanger({ compte: x, role: e.target.value as Role })}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select></td><td><span className={`${styles.statut} ${x.status === "Actif" ? styles.actif : x.status === "En attente" ? styles.attente : styles.inactif}`}>{x.status}</span></td><td>{x.date}</td><td>{actionsDe(x).map((action) => <button key={action} type="button" className="btn btn--sm btn--outline" disabled={occupe} aria-label={`${LIBELLES[action].bouton} ${x.name}`} onClick={() => demander(x, action)}>{LIBELLES[action].bouton}</button>)}</td></tr>)}
            </tbody></table></div>
          ) : <p className={styles.vide}>{etat?.erreur ? "Liste indisponible." : query || role || status ? "Aucun compte ne correspond à ces filtres." : "Aucun compte à afficher."}</p>}
        </section>

        <section className={styles.liste} aria-labelledby="matrice-droits">
          <div className={styles.listeEntete}><div><h3 id="matrice-droits">Droits par rôle</h3><p>Résumé des accès prévus dans MNEMIA</p></div></div>
          <div className={styles.tableWrap}><table className={styles.matrice}><thead><tr><th>Accès</th><th>Étudiant</th><th>Enseignant</th><th>Personnel</th><th>Admin.</th></tr></thead><tbody>
            {DROITS.map((x) => <tr key={x.droit}><th scope="row">{x.droit}</th>{[x.etudiant, x.enseignant, x.personnel, x.admin].map((autorise, i) => <td key={i}><span className={autorise ? styles.oui : styles.non}>{autorise ? "Oui" : "—"}</span></td>)}</tr>)}
          </tbody></table></div>
        </section>
      </div>
      <Dialogue ouvert={!!aConfirmer} onFermer={() => setAConfirmer(null)} titre={aConfirmer ? `${LIBELLES[aConfirmer.action].bouton} ce compte ?` : ""}>
        <p>{aConfirmer?.action === "reject" ? "L’inscription de" : "L’accès de"} <strong>{aConfirmer?.compte.name}</strong> {aConfirmer?.action === "reject" ? "sera refusée." : "sera bloqué et ses sessions ouvertes seront fermées."}</p>
        <div className="year-options">
          <button type="button" className="btn btn--sm btn--outline" onClick={() => setAConfirmer(null)}>Annuler</button>
          <button type="button" className="btn btn--sm btn--primary" disabled={occupe} onClick={() => aConfirmer && void agir(aConfirmer.compte, aConfirmer.action)}>{aConfirmer ? LIBELLES[aConfirmer.action].bouton : ""}</button>
        </div>
      </Dialogue>
      <Dialogue ouvert={!!aChanger} onFermer={() => setAChanger(null)} titre="Changer le rôle ?">
        <p><strong>{aChanger?.compte.name}</strong> passera de {aChanger?.compte.role} à <strong>{aChanger?.role}</strong>. Ses droits changent immédiatement.</p>
        <div className="year-options">
          <button type="button" className="btn btn--sm btn--outline" onClick={() => setAChanger(null)}>Annuler</button>
          <button type="button" className="btn btn--sm btn--primary" disabled={occupe} onClick={() => void changerRole()}>Changer le rôle</button>
        </div>
      </Dialogue>
      <Dialogue ouvert={!!creation} onFermer={() => setCreation(null)} titre="Créer un compte du personnel">
        {creation && (
          <form className={styles.formulaire} onSubmit={(e) => { e.preventDefault(); void creer(); }} noValidate>
            {([["full_name", "Nom complet", "text"], ["email", "Adresse électronique", "email"], ["grade", "Fonction (facultatif)", "text"], ["password", "Mot de passe initial", "password"]] as const).map(([champ, libelle, type]) => (
              <label key={champ}>{libelle}<input type={type} value={creation[champ]} autoComplete={type === "password" ? "new-password" : "off"} onChange={(e) => setCreation({ ...creation, [champ]: e.target.value })} /></label>
            ))}
            <label>Rôle<select value={creation.role} onChange={(e) => setCreation({ ...creation, role: e.target.value as NouveauPersonnel["role"] })}><option>Personnel</option><option>Administrateur</option></select></label>
            {erreurCreation && <p className={styles.indisponible} role="alert">{erreurCreation}</p>}
            <div className="year-options">
              <button type="button" className="btn btn--sm btn--outline" onClick={() => setCreation(null)}>Annuler</button>
              <button type="submit" className="btn btn--sm btn--primary" disabled={occupe}>Créer le compte</button>
            </div>
          </form>
        )}
      </Dialogue>
    </AppShell>
  );
}
