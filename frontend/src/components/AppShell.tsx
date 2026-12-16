import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { initials, useAuth } from "../auth/AuthContext";
import { usePwaInstall } from "../hooks/usePwaInstall";
import { useBadges } from "../hooks/useBadges";
import { IconDb, IconGrad, IconHistory, IconLibrary, IconList, IconLogout, IconPhone, IconScan, IconSearch, IconStats, IconUpload, IconUser, IconUsers, IconX } from "./Icon";
import { LogoMark } from "./Logo";
import { useToast } from "./Toast";


type NavDef = { to: string; label: string; icon: ReactNode; badge?: number };

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const { user, hasRole } = useAuth();
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const badges = useBadges();
  useEffect(() => setOpen(false), [loc.pathname]);
  useEffect(() => { document.title = `${title} · MNEMIA`; }, [title]);

  const sz = 22;
  const catalogue: NavDef = { to: "/catalogue", label: "Catalogue", icon: <IconSearch size={sz} /> };
  const parPage: NavDef = { to: "/recherche-par-page", label: "Par page", icon: <IconScan size={sz} /> };
  let items: NavDef[];
  if (user?.roles.includes("admin")) {
    items = [catalogue, { to: "/memoires", label: "Mémoires", icon: <IconLibrary size={sz} /> },
      { to: "/comptes", label: "Comptes", icon: <IconUsers size={sz} /> }];
  } else if (user?.roles.includes("personnel")) {
    items = [catalogue, { to: "/import", label: "Importer", icon: <IconUpload size={sz} /> },
      { to: "/memoires", label: "Mémoires", icon: <IconLibrary size={sz} /> }];
  } else if (user?.roles.includes("enseignant")) {
    items = [catalogue, parPage, { to: "/encadrements", label: "Encadrements", icon: <IconGrad size={sz} /> }];
  } else {
    items = [catalogue, parPage, { to: "/profil", label: "Profil", icon: <IconUser size={sz} /> }];
  }
  void hasRole;

  return (
    <div className="shell">
      <header className="shell__bar">
        <div className="shell__tile"><LogoMark size={24} /></div>
        <h1 className="shell__title" style={{ margin: 0 }}>{title}</h1>
        <NavLink to="/profil" className="avatar" aria-label="Mon profil">{initials(user?.full_name ?? "")}</NavLink>
      </header>
      <main className="shell__main">{children}</main>

      <nav className="nav" aria-label="Navigation principale">
        <div className="nav__in">
          {items.map((it) => (
            <NavLink key={it.to} to={it.to} className="nav__item" aria-current={loc.pathname.startsWith(it.to) ? "page" : undefined}>
              <span className="nav__pill">{it.icon}</span>
              {it.label}
              {it.to === "/memoires" && badges.toVerify > 0 && <span className="nav__badge" aria-label={`${badges.toVerify} à vérifier`}>{badges.toVerify}</span>}
            </NavLink>
          ))}
          <button className="nav__item" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open}>
            <span className="nav__pill"><IconList size={sz} /></span>Menu
          </button>
        </div>
      </nav>
      {open && <Drawer onClose={() => setOpen(false)} />}
    </div>
  );
}

function Drawer({ onClose }: { onClose: () => void }) {
  const { user, hasRole, logout } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const badges = useBadges();
  const { canInstall, install } = usePwaInstall();
  const toast = useToast();

  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);

  const L = ({ to, icon, label, count }: { to: string; icon: ReactNode; label: string; count?: number }) => (
    <NavLink to={to} className="drawer__link" aria-current={loc.pathname.startsWith(to) ? "page" : undefined}>
      {icon}<span>{label}</span>{!!count && <span className="drawer__count">{count}</span>}
    </NavLink>
  );

  return (
    <div className="drawer-back" onClick={onClose}>
      <aside className="drawer" role="dialog" aria-modal="true" aria-label="Menu" onClick={(e) => e.stopPropagation()}>
        <div className="drawer__head">
          <div className="public__tile"><LogoMark size={30} /></div>
          <div><div className="public__brand" style={{ fontSize: 18 }}>MNEMIA</div><div className="public__sub">Archives des mémoires</div></div>
        </div>

        <div className="drawer__sec">CONSULTER</div>
        <L to="/catalogue" icon={<IconSearch size={20} />} label="Catalogue" />
        <L to="/recherche-par-page" icon={<IconScan size={20} />} label="Recherche par page" />
        {hasRole("enseignant") && <L to="/encadrements" icon={<IconGrad size={20} />} label="Mes encadrements" />}

        {hasRole("personnel") && (<>
          <div className="drawer__sec">GÉRER</div>
          <L to="/import" icon={<IconUpload size={20} />} label="Importer" />
          <L to="/memoires" icon={<IconLibrary size={20} />} label="Mémoires" count={badges.toVerify} />
          <L to="/statistiques" icon={<IconStats size={20} />} label="Statistiques" />
        </>)}

        {hasRole("admin") && (<>
          <div className="drawer__sec">ADMINISTRER</div>
          <L to="/comptes" icon={<IconUsers size={20} />} label="Comptes et rôles" count={badges.pendingAccounts} />
          <L to="/references" icon={<IconList size={20} />} label="Listes de référence" />
          <L to="/journal" icon={<IconHistory size={20} />} label="Journal" />
          <L to="/sauvegardes" icon={<IconDb size={20} />} label="Sauvegardes" />
        </>)}

        <button className="drawer__link drawer__install" style={{ marginTop: 28 }}
          onClick={async () => {
            if (canInstall) await install();
            else toast("Pour installer l'application : menu du navigateur, puis « Ajouter à l'écran d'accueil ».");
          }}>
          <IconPhone size={20} /><span>Installer l'application</span>
        </button>

        <div className="drawer__foot">
          <L to="/profil" icon={<span className="avatar" style={{ width: 30, height: 30 }}>{initials(user?.full_name ?? "")}</span>} label={user?.full_name ?? "Profil"} />
          <button className="drawer__link" onClick={() => { logout(); nav("/connexion", { replace: true }); }}>
            <IconLogout size={20} /><span>Se déconnecter</span>
          </button>
        </div>
      </aside>
      <button className="drawer__close" aria-label="Fermer le menu" onClick={onClose}><IconX size={20} /></button>
    </div>
  );
}
