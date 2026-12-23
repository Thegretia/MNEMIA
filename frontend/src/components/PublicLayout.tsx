import type { ReactNode } from "react";
import iconMnemia from "../assets/icon-mnemia.png";
import { LogoMark } from "./Logo";

/** Variante "bandeau" : connexion, inscription, compte en attente / bloqué. */
export function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className="public">
      <header className="public__bar">
        <div className="public__tile"><img src={iconMnemia} alt="" /></div>
        <div>
          <div className="public__brand">MNEMIA</div>
          <div className="public__sub">Archives des mémoires · ENSPD</div>
        </div>
      </header>
      <main className="public__main">{children}</main>
    </div>
  );
}

/** Variante "sobre" (logo centré) : confirmation d'adresse. */
export function PlainLayout({ children }: { children: ReactNode }) {
  return (
    <div className="public public--plain">
      <main className="public__main">
        <div className="plain-brand"><LogoMark size={34} /><span>MNEMIA</span></div>
        {children}
      </main>
    </div>
  );
}
