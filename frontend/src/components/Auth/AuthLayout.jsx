import React from 'react';
import logoTile from "../../assets/logo-tile.png";
import logoMark from "../../assets/logo-mark.png";

// variant "centered" : logo centré sur fond clair (mot de passe oublié)
// variant "banner"   : bandeau vert "MNEMIA — Archives des mémoires — ENSPD" (écrans d'état)
// TODO : remplacer les deux PNG provisoires par les SVG de la charte.
export default function AuthLayout({ variant = "centered", children }) {
  return (
    <div className="page">
      {variant === "banner" ? (
        <header className="banner">
          <img src={logoTile} alt="" />
          <div>
            <div className="banner__name">MNEMIA</div>
            <div className="banner__sub">Archives des mémoires — ENSPD</div>
          </div>
        </header>
      ) : (
        <div className="brand"><img src={logoMark} alt="" /><span>MNEMIA</span></div>
      )}
      <main className="wrap" style={variant === "banner" ? { paddingTop: "var(--space-4)" } : undefined}>{children}</main>
    </div>
  );
}

