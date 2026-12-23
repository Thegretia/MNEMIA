import { Bell, Bot, BookOpen, ChevronDown, CircleUserRound, LogOut, Menu as MenuIcon, Search, Upload, UsersRound, UserRound } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { initials, useAuth } from "../auth/AuthContext";
import { useBadges } from "../hooks/useBadges";
import iconMnemia from "../assets/icon-mnemia.png";
import { MenuLateral } from "./MenuLateral";
import styles from "./TopNav.module.css";

const closeTimers = new WeakMap<HTMLDetailsElement, number>();

function entrerMenu(event: React.MouseEvent<HTMLDetailsElement>) {
  const menu = event.currentTarget;
  const timer = closeTimers.get(menu);
  if (timer !== undefined) window.clearTimeout(timer);
  menu.open = true;
}

function sortirMenu(event: React.MouseEvent<HTMLDetailsElement>) {
  const menu = event.currentTarget;
  const timer = window.setTimeout(() => {
    if (!menu.matches(":hover")) menu.open = false;
  }, 220);
  closeTimers.set(menu, timer);
}

function lienClass({ isActive }: { isActive: boolean }) {
  return `${styles.lien} ${isActive ? styles.actif : ""}`;
}

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [menuMobileOuvert, setMenuMobileOuvert] = useState(false);
  const badges = useBadges();
  const roles = user?.roles ?? [];
  const administration = roles.includes("admin");
  const gestion = administration || roles.includes("personnel");
  const menuMobile = administration
    ? [{ to: "/catalogue", label: "Catalogue", icon: Search }, { to: "/assistant", label: "Assistant IA", icon: Bot }, { to: "/memoires", label: "Mémoires", icon: BookOpen }]
    : roles.includes("personnel")
      ? [{ to: "/catalogue", label: "Catalogue", icon: Search }, { to: "/assistant", label: "Assistant IA", icon: Bot }, { to: "/import", label: "Déposer", icon: Upload }]
      : roles.includes("enseignant")
        ? [{ to: "/catalogue", label: "Catalogue", icon: Search }, { to: "/assistant", label: "Assistant IA", icon: Bot }, { to: "/encadrements", label: "Encadrements", icon: UsersRound }]
        : [{ to: "/catalogue", label: "Catalogue", icon: Search }, { to: "/assistant", label: "Assistant IA", icon: Bot }, { to: "/profil", label: "Profil", icon: CircleUserRound }];

  useEffect(() => { document.title = `${title} · MNEMIA`; }, [title]);
  useEffect(() => {
    document.querySelectorAll<HTMLDetailsElement>(`details.${styles.menu}[open]`).forEach((menu) => { menu.open = false; });
  }, [location.pathname, location.search]);

  async function seDeconnecter() {
    if (await logout()) navigate("/connexion", { replace: true });
  }

  return (
    <div className={styles.shell}>
      <header className={styles.header}>
        <div className={styles.barre}>
          <Link to="/catalogue" className={styles.marque} aria-label="MNEMIA, accueil">
            <span className={styles.logo}><img src={iconMnemia} alt="" /></span><span>MNEMIA</span>
          </Link>

          <nav className={styles.navigation} aria-label="Navigation principale">
            <NavLink to="/catalogue" className={lienClass}>Catalogue</NavLink>
            <NavLink to="/assistant" className={lienClass}>Assistant IA</NavLink>
            {gestion && <NavLink to="/import" className={lienClass}>Déposer</NavLink>}
            {gestion && <NavLink to="/memoires" className={lienClass}>Mémoires{badges.toVerify > 0 && <span className={styles.badge}>{badges.toVerify}</span>}</NavLink>}
            {roles.includes("enseignant") && <NavLink to="/encadrements" className={lienClass}>Encadrements</NavLink>}
            {gestion && <NavLink to="/statistiques" className={lienClass}>Statistiques</NavLink>}
            {administration && (
              <details className={styles.menu} onMouseEnter={entrerMenu} onMouseLeave={sortirMenu}>
                <summary className={styles.summary}>Administration <ChevronDown size={15} /></summary>
                <div className={`${styles.dropdown} ${styles.dropdownEnd}`}>
                  <NavLink to="/comptes" className={lienClass}>Comptes et rôles</NavLink>
                  <NavLink to="/references" className={lienClass}>Listes de référence</NavLink>
                  <NavLink to="/journal" className={lienClass}>Journal d’audit</NavLink>
                  <NavLink to="/sauvegardes" className={lienClass}>Sauvegardes</NavLink>
                </div>
              </details>
            )}
          </nav>

          <div className={styles.actions}>
            {/* La cloche ne signale que les fiches à vérifier : inutile (et inerte) pour les autres comptes. */}
            {gestion && (
              <button className={styles.iconeAction} type="button" aria-label={badges.toVerify ? `${badges.toVerify} mémoires à vérifier` : "Aucune notification"} title={badges.toVerify ? `${badges.toVerify} mémoires à vérifier` : "Aucune notification"} onClick={() => navigate("/memoires")}>
                <Bell size={18} />{badges.toVerify > 0 && <span className={styles.point} />}
              </button>
            )}
            <details className={`${styles.menu} ${styles.compte}`} onMouseEnter={entrerMenu} onMouseLeave={sortirMenu}>
              <summary className={styles.compteSummary} aria-label={`Compte de ${user?.full_name ?? "l’utilisateur"}`}>
                <span className={styles.avatar}>{initials(user?.full_name ?? "")}</span><ChevronDown size={14} />
              </summary>
              <div className={`${styles.dropdown} ${styles.dropdownEnd}`}>
                <div className={styles.identite}><strong>{user?.full_name}</strong><span>{user?.roles.join(" · ")}</span></div>
                <NavLink to="/profil" className={lienClass}><UserRound size={16} /> Mon profil</NavLink>
                <button type="button" className={styles.actionMenu} onClick={() => void seDeconnecter()}><LogOut size={16} /> Se déconnecter</button>
              </div>
            </details>
          </div>
        </div>
        <h1 className="sr-only">{title}</h1>
      </header>
      <main className={styles.main} key={location.pathname}>{children}</main>
      <nav className={styles.mobileNav} aria-label="Navigation mobile">
        {menuMobile.map(({ to, label, icon: Icon }) => {
          const active = to.includes("?") ? location.pathname === "/catalogue" && location.search.includes("mode=page") : location.pathname === to && !(to === "/catalogue" && location.search.includes("mode=page")) || (to === "/memoires" && location.pathname.startsWith("/revue"));
          return <NavLink key={to} to={to} className={`${styles.mobileLink} ${active ? styles.mobileActive : ""}`} aria-current={active ? "page" : undefined}><Icon size={20} aria-hidden="true" /><span>{label}</span>{to === "/memoires" && badges.toVerify > 0 && <span className={styles.mobileBadge}>{badges.toVerify}</span>}</NavLink>;
        })}
        <button type="button" className={`${styles.mobileLink} ${menuMobileOuvert ? styles.mobileActive : ""}`} onClick={() => setMenuMobileOuvert(true)} aria-expanded={menuMobileOuvert} aria-label="Ouvrir le menu complet"><MenuIcon size={20} aria-hidden="true" /><span>Menu</span></button>
      </nav>
      {menuMobileOuvert && (
        <div role="dialog" aria-modal="true" aria-label="Menu principal" style={{ display: "contents" }} onKeyDown={(e) => { if (e.key === "Escape") setMenuMobileOuvert(false); }}>
          <MenuLateral ouvert onFermer={() => setMenuMobileOuvert(false)} />
          <button className={styles.fermerTiroir} type="button" aria-label="Fermer le menu" onClick={() => setMenuMobileOuvert(false)}>×</button>
        </div>
      )}
    </div>
  );
}
