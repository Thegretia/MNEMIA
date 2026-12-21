import {
  ChevronDown,
  Download,
  GraduationCap,
  LogIn,
  MonitorSmartphone,
  ScanSearch,
  ScanText,
  Share,
  Upload,
  UserCheck,
  UserPlus,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type CSSProperties } from "react";
import { Link, Navigate } from "react-router-dom";
import photoEncadrante from "../assets/landing/armielle-noulapeu-ngaffo.jpg";
import iconeBlanche from "../assets/landing/icone-mnemia-blanche.png";
import logo from "../assets/landing/logo-mnemia.png";
import afficheVideo from "../assets/landing/mnemia-motion-affiche.jpg";
import video from "../assets/landing/mnemia-motion.mp4";
import { useAuth } from "../auth/AuthContext";
import { usePwaInstall } from "../hooks/usePwaInstall";
import { useReveal } from "../hooks/useReveal";
import "../styles/landing.css";
import { LANGUES, textes, type Langue, type TextesAccueil } from "./landingTexts";

/** Fichier déposé à la main dans frontend/public/contributeurs/. */
const LISTE_CONTRIBUTEURS = "/contributeurs/liste-des-contributeurs.pdf";
const CLE_LANGUE = "mnemia.langue";
const ICONES_ETAPES = [Upload, ScanText, UserCheck, ScanSearch];

/** Rang d'apparition : sert à décaler les animations (variable CSS --rang). */
const rang = (n: number) => ({ "--rang": n }) as CSSProperties;

function lireLangue(): Langue {
  try {
    return localStorage.getItem(CLE_LANGUE) === "en" ? "en" : "fr";
  } catch {
    return "fr";
  }
}

/** Vrai quand MNEMIA est ouverte comme application installée (et non dans un onglet). */
function estApplicationInstallee() {
  return (
    window.matchMedia?.("(display-mode: standalone)").matches === true ||
    (navigator as Navigator & { standalone?: boolean }).standalone === true
  );
}

/** iPhone et iPad (iPadOS se présente comme un Mac tactile) : pas de fenêtre d'installation. */
function estAppareilApple() {
  const { userAgent, maxTouchPoints } = navigator;
  return /iPhone|iPad|iPod/i.test(userAgent) || (/Macintosh/i.test(userAgent) && maxTouchPoints > 1);
}

/**
 * Page d'accueil publique (/).
 * Déjà connecté : on passe directement au catalogue.
 * Application installée sans session : on ouvre la connexion, sans page d'accueil.
 */
export default function Landing() {
  const { user, loading } = useAuth();
  const [langue, setLangue] = useState<Langue>(lireLangue);
  const installee = estApplicationInstallee();
  const page = useReveal<HTMLDivElement>(!loading && !user && !installee);
  const t = textes[langue];

  function changerLangue(nouvelle: Langue) {
    setLangue(nouvelle);
    try {
      localStorage.setItem(CLE_LANGUE, nouvelle);
    } catch {
      /* stockage indisponible (navigation privée) : le choix vaut pour cette visite */
    }
  }

  if (loading) return <div className="landing__wait" aria-busy="true" />;
  if (user) return <Navigate to="/catalogue" replace />;
  if (installee) return <Navigate to="/connexion" replace />;

  return (
    <div className="landing" ref={page} lang={langue}>
      <div className="landing__progress" aria-hidden="true" />

      <header className="landing__hero">
        <div className="landing__langs" role="group" aria-label={t.choixLangue}>
          {LANGUES.map((code) => (
            <button
              key={code}
              type="button"
              lang={code}
              className="landing__lang"
              aria-pressed={langue === code}
              onClick={() => changerLangue(code)}
            >
              {code.toUpperCase()}
            </button>
          ))}
        </div>

        <div className="landing__hero-content">
          <h1 className="landing__brand">
            <img src={logo} alt="MNEMIA" className="landing__logo" width="720" height="473" />
          </h1>
          <p className="landing__slogan landing__enter" style={rang(1)}>
            {t.slogan.map((mot, index) => (
              <span key={mot}>
                {index > 0 && <span className="landing__sep" aria-hidden="true">·</span>}
                {mot}
              </span>
            ))}
          </p>
          <p className="landing__lead landing__enter" style={rang(2)}>{t.accroche}</p>
          <div className="landing__actions landing__enter" style={rang(3)}>
            <Link to="/connexion" className="landing__btn landing__btn--primary">
              <LogIn size={18} aria-hidden="true" />
              {t.seConnecter}
            </Link>
            <Link to="/inscription" className="landing__btn landing__btn--outline">
              <UserPlus size={18} aria-hidden="true" />
              {t.creerCompte}
            </Link>
          </div>
          <div className="landing__enter" style={rang(4)}>
            <InstallButton t={t.installation} />
          </div>
        </div>
        <a href="#fonctionnement" className="landing__discover">
          {t.decouvrir}
          <ChevronDown size={20} aria-hidden="true" />
        </a>
      </header>

      <main>
        <section id="fonctionnement" className="landing__section" aria-labelledby="landing-titre-fonctionnement">
          <div className="landing__container">
            <div className="landing__head" data-reveal="">
              <p className="landing__eyebrow">{t.fonctionnement.surtitre}</p>
              <h2 id="landing-titre-fonctionnement">{t.fonctionnement.titre}</h2>
              <p className="landing__intro">{t.fonctionnement.introduction}</p>
            </div>

            <div className="landing__how">
              <ol className="landing__steps">
                {t.fonctionnement.etapes.map(({ titre, texte }, index) => {
                  const Icone = ICONES_ETAPES[index];
                  return (
                    <li key={index} className="landing__step" data-reveal="left" style={rang(index)}>
                      <span className="landing__step-icon" aria-hidden="true">
                        <Icone size={22} />
                      </span>
                      <div>
                        <p className="landing__step-num">{t.fonctionnement.etape} {index + 1}</p>
                        <h3 className="landing__step-title">{titre}</h3>
                        <p className="landing__step-text">{texte}</p>
                      </div>
                    </li>
                  );
                })}
              </ol>

              <figure className="landing__video" data-reveal="right" style={rang(1)}>
                <PresentationVideo description={t.fonctionnement.descriptionVideo} />
                <figcaption>{t.fonctionnement.legendeVideo}</figcaption>
              </figure>
            </div>
          </div>
        </section>

        <section
          id="contributeurs"
          className="landing__section landing__section--light"
          aria-labelledby="landing-titre-contributeurs"
        >
          <div className="landing__container">
            <div className="landing__head" data-reveal="">
              <p className="landing__eyebrow">{t.contributeurs.surtitre}</p>
              <h2 id="landing-titre-contributeurs">{t.contributeurs.titre}</h2>
              <p className="landing__intro">
                {t.contributeurs.formation} · <span className="landing__nowrap">ENSPD · 2026-2027</span>
              </p>
            </div>

            <div className="landing__cards">
              <article className="landing__card" data-reveal="zoom">
                <img
                  src={photoEncadrante}
                  alt=""
                  className="landing__portrait"
                  width="400"
                  height="400"
                  loading="lazy"
                />
                <div>
                  <p className="landing__card-label">{t.contributeurs.encadrement}</p>
                  <h3 className="landing__card-title">Dr. Armielle Noulapeu Ngaffo</h3>
                  <p className="landing__card-text" lang="en">{t.contributeurs.titreEncadrante}</p>
                </div>
              </article>

              <article className="landing__card" data-reveal="zoom" style={rang(1)}>
                <span className="landing__card-icon" aria-hidden="true">
                  <GraduationCap size={26} />
                </span>
                <div className="landing__card-body">
                  <p className="landing__card-label">{t.contributeurs.realisation}</p>
                  <h3 className="landing__card-title">{t.contributeurs.etudiants}</h3>
                  <p className="landing__card-text">{t.contributeurs.axes}</p>
                  <div className="landing__download">
                    <span>{t.contributeurs.liste}</span>
                    <a
                      href={LISTE_CONTRIBUTEURS}
                      download="MNEMIA-contributeurs.pdf"
                      className="landing__icon-btn"
                      aria-label={t.contributeurs.telecharger}
                      title={t.contributeurs.telecharger}
                    >
                      <Download size={18} aria-hidden="true" />
                    </a>
                  </div>
                </div>
              </article>
            </div>
          </div>
        </section>
      </main>

      <footer className="landing__footer">
        <div className="landing__container landing__footer-inner">
          <div className="landing__footer-brand">
            <img src={iconeBlanche} alt="" width="40" height="34" />
            <div>
              <p className="landing__footer-name">MNEMIA</p>
              <p className="landing__footer-text">{t.pied.signification}</p>
            </div>
          </div>
          <nav aria-label={t.pied.liens} className="landing__footer-links">
            <Link to="/connexion">{t.seConnecter}</Link>
            <Link to="/inscription">{t.creerCompte}</Link>
            <a href="#contributeurs">{t.pied.contributeurs}</a>
          </nav>
        </div>
        <p className="landing__container landing__footer-legal">{t.pied.mentions}</p>
      </footer>
    </div>
  );
}

/**
 * Installation de la PWA (option A, sans Play Store), avec le hook commun usePwaInstall :
 * fenêtre native sur Android, Chrome et Edge ; marche à suivre sur iPhone et iPad ;
 * rien si l'application est déjà installée ou si le navigateur ne le permet pas.
 */
function InstallButton({ t }: { t: TextesAccueil["installation"] }) {
  const { canInstall, install } = usePwaInstall();
  const [aideOuverte, setAideOuverte] = useState(false);
  const idAide = useId();

  if (estApplicationInstallee()) return null;

  if (canInstall) {
    return (
      <div className="landing__install">
        <button type="button" className="landing__install-btn" onClick={() => void install()}>
          <MonitorSmartphone size={18} aria-hidden="true" />
          {t.bouton}
        </button>
      </div>
    );
  }

  if (!estAppareilApple()) return null;

  return (
    <div className="landing__install">
      <button
        type="button"
        className="landing__install-btn"
        aria-expanded={aideOuverte}
        aria-controls={idAide}
        onClick={() => setAideOuverte((ouverte) => !ouverte)}
      >
        <MonitorSmartphone size={18} aria-hidden="true" />
        {t.bouton}
      </button>
      {aideOuverte && (
        <p id={idAide} className="landing__install-help">
          {t.aideAvant} <Share size={16} aria-hidden="true" className="landing__inline-icon" /> {t.aidePartager}
          {t.aideApres}
        </p>
      )}
    </div>
  );
}

/**
 * Lecture automatique (sans le son) quand la vidéo est à l'écran, pause quand elle en sort.
 * Désactivée si l'utilisateur a demandé à réduire les animations.
 */
function PresentationVideo({ description }: { description: string }) {
  const lecteur = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const element = lecteur.current;
    const mouvementReduit = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;
    if (!element || mouvementReduit || !("IntersectionObserver" in window)) return undefined;

    let enPauseAutomatique = true;
    const observateur = new IntersectionObserver(
      ([entree]) => {
        if (entree.isIntersecting && enPauseAutomatique) {
          element.play().catch(() => {});
          enPauseAutomatique = false;
        } else if (!entree.isIntersecting && !element.paused) {
          element.pause();
          enPauseAutomatique = true;
        }
      },
      { threshold: 0.5 },
    );
    observateur.observe(element);
    return () => observateur.disconnect();
  }, []);

  return (
    <video
      ref={lecteur}
      src={video}
      poster={afficheVideo}
      controls
      muted
      loop
      playsInline
      preload="metadata"
      aria-label={description}
    />
  );
}
