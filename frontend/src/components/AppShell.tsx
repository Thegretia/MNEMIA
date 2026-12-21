import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { initials, useAuth } from "../auth/AuthContext";
import { useBadges } from "../hooks/useBadges";
import { useEcranLarge } from "../hooks/useEcranLarge";
import "../styles/shell-desktop.css";
import { IconGrad, IconLibrary, IconList, IconScan, IconSearch, IconUpload, IconUser, IconUsers, IconX } from "./Icon";
import { LogoMark } from "./Logo";
import { MenuLateral } from "./MenuLateral";


type NavDef = { to: string; label: string; icon: ReactNode; badge?: number };

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const { user, hasRole } = useAuth();
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const badges = useBadges();
  useEffect(() => setOpen(false), [loc.pathname]);
  useEffect(() => { document.title = `${title} · MNEMIA`; }, [title]);
  const large = useEcranLarge();

  if (large) {
    // Grand écran : menu latéral de Sandra (maquette 05) à la place de la barre du haut et du menu du bas.
    return (
      <div className="shell shell--large">
        <MenuLateral />
        <div>
          <h1 className="sr-only">{title}</h1>
          <main className="shell__main">{children}</main>
        </div>
      </div>
    );
  }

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
      {open && <TiroirMenu onClose={() => setOpen(false)} />}
    </div>
  );
}

/** Mobile : le menu de Sandra en tiroir (maquette m-05), ouvert par le bouton « Menu » du bas. */
function TiroirMenu({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);

  return (
    <>
      <MenuLateral ouvert onFermer={onClose} />
      <button className="tiroir__fermer" aria-label="Fermer le menu" onClick={onClose}><IconX size={20} /></button>
    </>
  );
}
