/**
 * MNEMIA · Page 5 — Cadre de navigation par rôle
 * ------------------------------------------------------------------
 * Ce fichier exporte :
 *   - <Sidebar />    : le menu latéral réutilisable (utilisé par Page6 et
 *                      par tous les écrans connectés).
 *   - <Icon />       : les icônes Lucide (SVG intégrés, aucune dépendance).
 *   - <Logo />       : le pictogramme MNEMIA.
 *   - chargerSession(): LE point de branchement avec l'API Flask.
 *   - default Page5  : l'écran de présentation de la maquette 05
 *                      (les 4 variantes de menu côte à côte).
 *
 * Le menu affiche l'union des rôles actifs du compte : un enseignant qui
 * est aussi personnel administratif voit les deux sections. Le serveur
 * revérifie chaque action (ce menu n'est qu'un confort d'affichage).
 */
import { useEffect, useState } from 'react';
import './naviagation.css';

/* =================================================================
 * 1. BRANCHEMENT API — à remplacer par un fetch vers Flask
 * =================================================================
 * Forme attendue (noms proches du cahier des charges) :
 * {
 *   utilisateur: { id, nom, prenom, email, roles: ['etudiant'|'enseignant'|
 *                  'personnel'|'administrateur'], sexe: 'F'|'M' },
 *   compteurs:   { memoires_a_verifier: number, inscriptions_en_attente: number }
 * }
 *
 * Exemple Flask :
 *   const res = await fetch('/api/auth/me', { credentials: 'include' });
 *   if (!res.ok) throw new Error('Session expirée');
 *   return res.json();
 */
export async function chargerSession() {
  // --- Données fictives (à supprimer quand l'API est prête) ---
  return {
    utilisateur: {
      id: 1,
      nom: 'Ngo Bassa',
      prenom: 'Line',
      email: 'line.ngobassa@enspd.cm',
      roles: ['etudiant'],
      sexe: 'F',
    },
    compteurs: { memoires_a_verifier: 4, inscriptions_en_attente: 3 },
  };
}

/* =================================================================
 * 2. ICÔNES (Lucide, licence ISC) — SVG intégrés
 * ================================================================= */
const ICONES = {
  search: <><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /></>,
  scanSearch: (
    <>
      <path d="M3 7V5a2 2 0 0 1 2-2h2" /><path d="M17 3h2a2 2 0 0 1 2 2v2" />
      <path d="M21 17v2a2 2 0 0 1-2 2h-2" /><path d="M7 21H5a2 2 0 0 1-2-2v-2" />
      <circle cx="12" cy="12" r="3" /><path d="m16 16-1.9-1.9" />
    </>
  ),
  graduationCap: (
    <>
      <path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z" />
      <path d="M22 10v6" /><path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5" />
    </>
  ),
  upload: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="17 8 12 3 7 8" /><line x1="12" x2="12" y1="3" y2="15" /></>,
  library: <><path d="m16 6 4 14" /><path d="M12 6v14" /><path d="M8 8v12" /><path d="M4 4v16" /></>,
  chart: <><path d="M3 3v16a2 2 0 0 0 2 2h16" /><path d="M18 17V9" /><path d="M13 17V5" /><path d="M8 17v-3" /></>,
  users: (
    <>
      <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" />
      <path d="M22 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </>
  ),
  list: <><path d="M3 12h.01" /><path d="M3 18h.01" /><path d="M3 6h.01" /><path d="M8 12h13" /><path d="M8 18h13" /><path d="M8 6h13" /></>,
  history: <><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" /><path d="M3 3v5h5" /><path d="M12 7v5l4 2" /></>,
  database: <><ellipse cx="12" cy="5" rx="9" ry="3" /><path d="M3 5V19A9 3 0 0 0 21 19V5" /><path d="M3 12A9 3 0 0 0 21 12" /></>,
  smartphone: <><rect width="14" height="20" x="5" y="2" rx="2" ry="2" /><path d="M12 18h.01" /></>,
  logOut: <><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><polyline points="16 17 21 12 16 7" /><line x1="21" x2="9" y1="12" y2="12" /></>,
  x: <><path d="M18 6 6 18" /><path d="m6 6 12 12" /></>,
  download: <><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><polyline points="7 10 12 15 17 10" /><line x1="12" x2="12" y1="15" y2="3" /></>,
  fileText: (
    <>
      <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" /><path d="M14 2v4a2 2 0 0 0 2 2h4" />
      <path d="M10 9H8" /><path d="M16 13H8" /><path d="M16 17H8" />
    </>
  ),
  chevronLeft: <path d="m15 18-6-6 6-6" />,
  chevronRight: <path d="m9 18 6-6-6-6" />,
  menu: <><line x1="4" x2="20" y1="12" y2="12" /><line x1="4" x2="20" y1="6" y2="6" /><line x1="4" x2="20" y1="18" y2="18" /></>,
};

export function Icon({ name, size = 18, strokeWidth = 1.75, className = '' }) {
  return (
    <svg
      className={`mn-icon ${className}`}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {ICONES[name]}
    </svg>
  );
}

/* =================================================================
 * 3. LOGO MNEMIA (pictogramme vectoriel tiré de la charte)
 * ================================================================= */
export function Logo({ size = 40 }) {
  return (
    <span className="p5-logo" style={{ width: size, height: size }}>
      <svg viewBox="350 150 840 720" width={size * 0.72} height={size * 0.72} aria-hidden="true">
        {/* zones Argile solaire */}
        <polygon points="625,475 1092,738 1092,797 972,797 625,600" fill="#E5A17E" />
        <polygon points="832,512 912,466 912,557" fill="#E5A17E" />
        <polygon points="982,430 1092,366 1092,660 982,598" fill="#E5A17E" />
        {/* contour Encre forestière */}
        <g fill="none" stroke="#24423B" strokeWidth="70" strokeLinejoin="round" strokeLinecap="round">
          <path d="M405 815 V315 L595 210 L765 305 L945 210 L1130 315 V815 H955 L595 610 V815 Z" />
          <path d="M595 610 V420 L1130 725" />
          <path d="M765 492 L1130 300" />
          <path d="M947 400 V585" />
        </g>
      </svg>
    </span>
  );
}

/* =================================================================
 * 4. CONFIGURATION DU MENU PAR RÔLE
 * =================================================================
 * Chaque entrée indique les rôles qui la voient. L'administrateur voit
 * aussi la section « Gérer » (cf. cahier des charges, écrans 13 à 17).
 */
export const LIBELLES_ROLES = {
  etudiant: { F: 'Étudiante', M: 'Étudiant' },
  enseignant: { F: 'Enseignante', M: 'Enseignant' },
  personnel: { F: 'Personnel administratif', M: 'Personnel administratif' },
  administrateur: { F: 'Administratrice', M: 'Administrateur' },
};

const TOUS = ['etudiant', 'enseignant', 'personnel', 'administrateur'];
const GESTION = ['personnel', 'administrateur'];

export const MENU = [
  {
    section: 'Consulter',
    items: [
      { id: 'catalogue', label: 'Catalogue', icon: 'search', roles: TOUS },
      { id: 'recherche-page', label: 'Recherche par page', icon: 'scanSearch', roles: TOUS },
      { id: 'mes-encadrements', label: 'Mes encadrements', icon: 'graduationCap', roles: ['enseignant'] },
    ],
  },
  {
    section: 'Gérer',
    items: [
      { id: 'import', label: 'Importer', icon: 'upload', roles: GESTION },
      { id: 'memoires', label: 'Mémoires', icon: 'library', roles: GESTION, compteur: 'memoires_a_verifier' },
      { id: 'statistiques', label: 'Statistiques', icon: 'chart', roles: GESTION },
    ],
  },
  {
    section: 'Administrer',
    items: [
      { id: 'comptes', label: 'Comptes et rôles', icon: 'users', roles: ['administrateur'], compteur: 'inscriptions_en_attente' },
      { id: 'listes', label: 'Listes de référence', icon: 'list', roles: ['administrateur'] },
      { id: 'journal', label: 'Journal', icon: 'history', roles: ['administrateur'] },
      { id: 'sauvegardes', label: 'Sauvegardes', icon: 'database', roles: ['administrateur'] },
    ],
  },
];

/** Construit le menu visible pour l'union des rôles du compte. */
export function menuPourRoles(roles = []) {
  return MENU.map((s) => ({
    ...s,
    items: s.items.filter((it) => it.roles.some((r) => roles.includes(r))),
  })).filter((s) => s.items.length > 0);
}

function initiales(u) {
  // On ignore les titres (Pr., Dr.) : « Pr. Mbarga Étienne » → « ME »
  const sansTitre = (s) => (s || '').replace(/^\s*(Pr|Dr|Mme|M)\.?\s+/i, '').trim();
  const p = sansTitre(u?.prenom)[0] || '';
  const n = sansTitre(u?.nom)[0] || '';
  return (n + p).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toUpperCase();
}

function libelleRole(u) {
  const roles = u?.roles || [];
  // On affiche le rôle le plus élevé
  const ordre = ['administrateur', 'personnel', 'enseignant', 'etudiant'];
  const r = ordre.find((x) => roles.includes(x)) || 'etudiant';
  return LIBELLES_ROLES[r][u?.sexe === 'F' ? 'F' : 'M'];
}

/* Installation PWA : capte l'évènement beforeinstallprompt du navigateur */
function useInstallPwa() {
  const [evt, setEvt] = useState(null);
  useEffect(() => {
    const h = (e) => { e.preventDefault(); setEvt(e); };
    window.addEventListener('beforeinstallprompt', h);
    return () => window.removeEventListener('beforeinstallprompt', h);
  }, []);
  return async () => {
    if (!evt) return false;
    evt.prompt();
    await evt.userChoice;
    setEvt(null);
    return true;
  };
}

/* =================================================================
 * 5. COMPOSANT <Sidebar />
 * =================================================================
 * Props :
 *   utilisateur  { nom, prenom, roles[], sexe }
 *   compteurs    { memoires_a_verifier, inscriptions_en_attente }
 *   actif        id de l'entrée active (ex. 'catalogue')
 *   onNavigate   (id) => void          — branchez votre routeur ici
 *   onLogout     () => void
 *   onProfil     () => void            — clic sur le bloc utilisateur
 *   ouvert       bool (mobile)         — menu déroulé sur petit écran
 *   onFermer     () => void (mobile)
 *   className    classes additionnelles
 */
export function Sidebar({
  utilisateur,
  compteurs = {},
  actif,
  onNavigate = () => {},
  onLogout = () => {},
  onProfil = () => {},
  ouvert = false,
  onFermer = () => {},
  className = '',
}) {
  const installer = useInstallPwa();
  const sections = menuPourRoles(utilisateur?.roles);

  const aller = (id) => { onNavigate(id); onFermer(); };

  return (
    <>
      <div className={`p5-overlay ${ouvert ? 'is-open' : ''}`} onClick={onFermer} />
      <aside className={`p5-sidebar ${ouvert ? 'is-open' : ''} ${className}`} aria-label="Navigation principale">
        <div className="p5-brand">
          <Logo />
          <div className="p5-brand-text">
            <span className="p5-brand-name">MNEMIA</span>
            <span className="p5-brand-sub">Archives des mémoires</span>
          </div>
        </div>

        <nav className="p5-nav">
          {sections.map((s) => (
            <div className="p5-section" key={s.section}>
              <div className="p5-section-title">{s.section}</div>
              <ul>
                {s.items.map((it) => {
                  const n = it.compteur ? compteurs[it.compteur] : 0;
                  const estActif = it.id === actif;
                  return (
                    <li key={it.id}>
                      <button
                        type="button"
                        className={`p5-item ${estActif ? 'is-active' : ''}`}
                        aria-current={estActif ? 'page' : undefined}
                        onClick={() => aller(it.id)}
                      >
                        <Icon name={it.icon} />
                        <span className="p5-item-label">{it.label}</span>
                        {n > 0 && <span className="p5-badge">{n}</span>}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        <div className="p5-bottom">
          <button
            type="button"
            className="p5-install"
            onClick={async () => {
              const ok = await installer();
              if (!ok) alert("Utilisez le menu de votre navigateur : « Installer l'application » ou « Ajouter à l'écran d'accueil ».");
            }}
          >
            <Icon name="smartphone" size={17} />
            <span>Installer l'application</span>
          </button>

          <div className="p5-sep" />

          <button type="button" className="p5-user" onClick={onProfil} title="Mon profil">
            <span className="p5-avatar">{initiales(utilisateur)}</span>
            <span className="p5-user-text">
              <span className="p5-user-name">{utilisateur ? `${utilisateur.nom} ${utilisateur.prenom}` : ''}</span>
              <span className="p5-user-role">{libelleRole(utilisateur)}</span>
            </span>
          </button>

          <button type="button" className="p5-item p5-logout" onClick={onLogout}>
            <Icon name="logOut" />
            <span className="p5-item-label">Déconnexion</span>
          </button>
        </div>
      </aside>
    </>
  );
}

/* =================================================================
 * 6. PAGE 5 — présentation de la maquette (4 rôles côte à côte)
 * =================================================================
 * Utile pour valider le rendu. Dans l'application réelle, utilisez
 * directement <Sidebar /> avec l'utilisateur renvoyé par chargerSession().
 */
const DEMO = [
  {
    titre: 'Étudiant', sous: 'Actions communes', actif: 'catalogue',
    utilisateur: { nom: 'Ngo Bassa', prenom: 'Line', roles: ['etudiant'], sexe: 'F' },
  },
  {
    titre: 'Enseignant', sous: '+ Mes encadrements', actif: 'mes-encadrements',
    utilisateur: { nom: 'Pr. Mbarga', prenom: 'Étienne', roles: ['enseignant'], sexe: 'M' },
  },
  {
    titre: 'Personnel administratif', sous: '+ Gérer', actif: 'import',
    utilisateur: { nom: 'Kamga', prenom: 'Sylvie', roles: ['personnel'], sexe: 'F' },
  },
  {
    titre: 'Administrateur', sous: '+ Gérer + Administrer', actif: 'comptes',
    utilisateur: { nom: 'Eyenga', prenom: 'Roger', roles: ['administrateur'], sexe: 'M' },
  },
];

export default function Page5() {
  const [compteurs, setCompteurs] = useState({});
  const [actifs, setActifs] = useState(DEMO.map((d) => d.actif));

  useEffect(() => {
    chargerSession().then((s) => setCompteurs(s.compteurs)).catch(() => {});
  }, []);

  return (
    <div className="p5-demo">
      <p className="p5-demo-intro">
        Le menu affiche l'union des rôles actifs du compte : un enseignant qui est aussi personnel
        administratif voit les deux sections. Le serveur revérifie chaque action.
      </p>
      <div className="p5-demo-grid">
        {DEMO.map((d, i) => (
          <div className="p5-demo-col" key={d.titre}>
            <h3 className="p5-demo-title">{d.titre}</h3>
            <p className="p5-demo-sub">{d.sous}</p>
            <Sidebar
              className="p5-sidebar--card"
              utilisateur={d.utilisateur}
              compteurs={compteurs}
              actif={actifs[i]}
              onNavigate={(id) => setActifs((a) => a.map((x, j) => (j === i ? id : x)))}
            />
          </div>
        ))}
      </div>
    </div>
  );
}
