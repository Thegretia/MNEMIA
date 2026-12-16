/**
 * MNEMIA · Page 6 — Catalogue / Rechercher un mémoire
 * ------------------------------------------------------------------
 * - Recherche par thème, auteur, encadrant, année, filière ou mot-clé (BF06)
 * - Filtres combinables, puces « Filtres actifs », effacement
 * - Tableau : thème, auteurs, encadrants, année, résumé, lien « PDF » (BF08)
 * - Ouverture de la fiche (clic sur la ligne) ou du PDF (≤ 3 clics)
 * - Export CSV de la liste affichée (BF15)
 * - Pagination
 *
 * Dépend de Page5.jsx (menu latéral, icônes). Placez Page5.jsx/.css et
 * Page6.jsx/.css dans le même dossier (ex. src/pages/).
 */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Sidebar, Icon, chargerSession } from '../navigation/naviagation';
import './catalogue.css';

/* =================================================================
 * 1. BRANCHEMENT API — remplacez le corps de ces deux fonctions
 * =================================================================
 * Noms de champs alignés sur le cahier des charges (« fiche ») :
 *   { id, theme, auteurs: string[], encadrants: string[], annee: number,
 *     filiere: string, resume: string, mots_cles: string[], pdf_url: string,
 *     statut: 'publie' | 'a_verifier' | 'depublie' | 'archive' }
 * RG05 : auteurs et encadrants sont des tableaux (un nom par entrée).
 * RG01 : le serveur ne renvoie que les fiches publiées aux étudiants
 *        et enseignants — le front ne fait que filtrer par sécurité.
 */

/** Listes des filtres (BF27 : filières, années, enseignants).
 *  Flask : GET /api/listes-reference  →  { encadrants, annees, filieres } */
export async function chargerListesReference() {
  // const res = await fetch('/api/listes-reference', { credentials: 'include' });
  // return res.json();
  const encadrants = [...new Set(MOCK_MEMOIRES.flatMap((m) => m.encadrants))].sort();
  const annees = [...new Set(MOCK_MEMOIRES.map((m) => m.annee))].sort((a, b) => b - a);
  const filieres = [...new Set(MOCK_MEMOIRES.map((m) => m.filiere))].sort();
  return { encadrants, annees, filieres };
}

/** Recherche dans le catalogue.
 *  criteres = { mot_cle, auteur, encadrant, annee, filiere, page, par_page }
 *  Flask : GET /api/memoires?mot_cle=…&auteur=…&encadrant=…&annee=…&filiere=…&page=1&par_page=10
 *          →  { resultats: Fiche[], total: number }
 */
export async function rechercherMemoires(criteres) {
  // const qs = new URLSearchParams(
  //   Object.entries(criteres).filter(([, v]) => v !== '' && v != null)
  // );
  // const res = await fetch(`/api/memoires?${qs}`, { credentials: 'include' });
  // if (!res.ok) throw new Error('Le service de recherche est indisponible.');
  // return res.json();

  // --- Simulation locale (à supprimer quand l'API est prête) ---
  await new Promise((r) => setTimeout(r, 150));
  const norm = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const { mot_cle, auteur, encadrant, annee, filiere, page = 1, par_page = 10 } = criteres;
  const filtres = MOCK_MEMOIRES.filter((m) => {
    if (m.statut !== 'publie') return false;
    if (mot_cle) {
      const texte = norm([m.theme, m.resume, m.filiere, ...m.auteurs, ...m.encadrants, ...m.mots_cles].join(' '));
      if (!texte.includes(norm(mot_cle))) return false;
    }
    if (auteur && !m.auteurs.some((a) => norm(a).includes(norm(auteur)))) return false;
    if (encadrant && !m.encadrants.includes(encadrant)) return false;
    if (annee && m.annee !== Number(annee)) return false;
    if (filiere && m.filiere !== filiere) return false;
    return true;
  });
  const debut = (page - 1) * par_page;
  return { resultats: filtres.slice(debut, debut + par_page), total: filtres.length };
}

const MOCK_MEMOIRES = [
  {
    id: 1, theme: 'Classification automatique des pages de garde par réseaux convolutifs légers',
    auteurs: ['Ngo Bassa Line'], encadrants: ['Pr. Mbarga Étienne'], annee: 2026, filiere: 'SDIA',
    resume: 'Ce travail propose une chaîne de classification combinant MobileNetV3 et un réseau récurrent pour identifier automatiquement les pages de garde des mémoires.',
    mots_cles: ['apprentissage profond', 'CNN', 'classification'], pdf_url: '/pdf/1.pdf', statut: 'publie',
  },
  {
    id: 2, theme: 'Détection d’intrusions dans les réseaux 5G par apprentissage profond',
    auteurs: ['Tchamba Arnaud', 'Fotso Mireille'], encadrants: ['Dr. Ekambi Paul'], annee: 2025, filiere: 'Réseaux et Télécoms',
    resume: 'Étude comparative de modèles profonds pour détecter les attaques sur un cœur de réseau 5G simulé.',
    mots_cles: ['apprentissage profond', 'sécurité', '5G'], pdf_url: '/pdf/2.pdf', statut: 'publie',
  },
  {
    id: 3, theme: 'Plateforme de télémédecine pour les centres de santé ruraux',
    auteurs: ['Abena Christelle'], encadrants: ['Dr. Nkoulou Samuel'], annee: 2025, filiere: 'Génie Logiciel',
    resume: 'Conception d’une application web légère permettant des consultations à distance avec pré-diagnostic assisté par apprentissage profond.',
    mots_cles: ['apprentissage profond', 'santé', 'web'], pdf_url: '/pdf/3.pdf', statut: 'publie',
  },
  {
    id: 4, theme: 'Prévision de la consommation électrique à Douala par réseaux récurrents',
    auteurs: ['Mouafo Kevin'], encadrants: ['Pr. Mbarga Étienne', 'Dr. Ekambi Paul'], annee: 2024, filiere: 'SDIA',
    resume: 'Modélisation de séries temporelles de consommation par LSTM et GRU, comparée à des modèles statistiques classiques.',
    mots_cles: ['apprentissage profond', 'LSTM', 'énergie'], pdf_url: '/pdf/4.pdf', statut: 'publie',
  },
  {
    id: 5, theme: 'Optimisation du routage dans les réseaux de capteurs sans fil',
    auteurs: ['Djoumessi Raoul'], encadrants: ['Dr. Ngassa Hélène'], annee: 2024, filiere: 'Réseaux et Télécoms',
    resume: 'Proposition d’un protocole de routage économe en énergie, évalué par simulation sur des topologies denses.',
    mots_cles: ['apprentissage profond', 'IoT', 'routage'], pdf_url: '/pdf/5.pdf', statut: 'publie',
  },
  {
    id: 6, theme: 'Système de recommandation de sujets de mémoire',
    auteurs: ['Essomba Diane'], encadrants: ['Dr. Nkoulou Samuel'], annee: 2023, filiere: 'Génie Logiciel',
    resume: 'Recommandation de sujets à partir des travaux déjà soutenus, afin de limiter les doublons entre promotions.',
    mots_cles: ['apprentissage profond', 'recommandation'], pdf_url: '/pdf/6.pdf', statut: 'publie',
  },
  {
    id: 7, theme: 'Gestion des stocks d’une pharmacie hospitalière',
    auteurs: ['Bilong Marc'], encadrants: ['Dr. Ngassa Hélène'], annee: 2023, filiere: 'Génie Logiciel',
    resume: 'Application de suivi des stocks et des dates de péremption pour une pharmacie hospitalière.',
    mots_cles: ['gestion', 'web'], pdf_url: '/pdf/7.pdf', statut: 'publie',
  },
  {
    id: 8, theme: 'Fiche en attente de vérification (non visible)',
    auteurs: ['Test'], encadrants: ['Dr. Ekambi Paul'], annee: 2026, filiere: 'SDIA',
    resume: '', mots_cles: [], pdf_url: '', statut: 'a_verifier',
  },
];

/* =================================================================
 * 2. Export CSV de la liste affichée (BF15)
 * ================================================================= */
function exporterCsv(lignes) {
  const entetes = ['Thème', 'Auteurs', 'Encadrants', 'Année', 'Filière', 'Résumé', 'PDF'];
  const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const corps = lignes.map((m) =>
    [m.theme, m.auteurs.join(' ; '), m.encadrants.join(' ; '), m.annee, m.filiere, m.resume,
     m.pdf_url ? new URL(m.pdf_url, window.location.origin).href : ''].map(esc).join(';')
  );
  // BOM UTF-8 + séparateur « ; » pour une ouverture correcte dans Excel (fr)
  const blob = new Blob(['﻿' + [entetes.map(esc).join(';'), ...corps].join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `mnemia-catalogue-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

const CRITERES_VIDES = { mot_cle: '', auteur: '', encadrant: '', annee: '', filiere: '' };
const PAR_PAGE = 10;

/* =================================================================
 * 3. COMPOSANT PAGE 6
 * =================================================================
 * Props (toutes optionnelles) :
 *   onNavigate(id)        navigation du menu (ex. 'recherche-page')
 *   onOuvrirFiche(fiche)  clic sur une ligne → écran 8 « Fiche mémoire »
 *   onOuvrirPdf(fiche)    bouton PDF → écran 9 « Lecteur PDF »
 *   onLogout()
 *   motCleInitial         mot-clé pré-rempli
 */
export default function Page6({
  onNavigate = () => {},
  onOuvrirFiche = () => {},
  onOuvrirPdf,
  onLogout = () => {},
  motCleInitial = 'apprentissage profond',
}) {
  const [session, setSession] = useState(null);
  const [listes, setListes] = useState({ encadrants: [], annees: [], filieres: [] });
  const [saisie, setSaisie] = useState({ ...CRITERES_VIDES, mot_cle: motCleInitial });
  const [criteres, setCriteres] = useState({ ...CRITERES_VIDES, mot_cle: motCleInitial });
  const [page, setPage] = useState(1);
  const [donnees, setDonnees] = useState({ resultats: [], total: 0 });
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState('');
  const [menuOuvert, setMenuOuvert] = useState(false);

  useEffect(() => {
    chargerSession().then(setSession).catch(() => {});
    chargerListesReference().then(setListes).catch(() => {});
  }, []);

  useEffect(() => {
    let annule = false;
    setChargement(true);
    setErreur('');
    rechercherMemoires({ ...criteres, page, par_page: PAR_PAGE })
      .then((d) => { if (!annule) setDonnees(d); })
      .catch((e) => { if (!annule) setErreur(e.message || 'Une erreur est survenue.'); })
      .finally(() => { if (!annule) setChargement(false); });
    return () => { annule = true; };
  }, [criteres, page]);

  const appliquer = useCallback((nouveaux) => {
    setCriteres(nouveaux);
    setPage(1);
  }, []);

  // Le mot-clé et l'auteur sont appliqués au clic sur « Rechercher » (ou Entrée) ;
  // les listes déroulantes s'appliquent immédiatement.
  const soumettre = (e) => { e.preventDefault(); appliquer({ ...saisie }); };
  const changerSelect = (champ) => (e) => {
    const s = { ...saisie, [champ]: e.target.value };
    setSaisie(s);
    appliquer({ ...criteres, [champ]: e.target.value });
  };
  const retirer = (champ) => {
    setSaisie((s) => ({ ...s, [champ]: '' }));
    appliquer({ ...criteres, [champ]: '' });
  };
  const toutEffacer = () => { setSaisie(CRITERES_VIDES); appliquer(CRITERES_VIDES); };

  const puces = useMemo(() => {
    const lib = { mot_cle: 'Mot-clé', auteur: 'Auteur', encadrant: 'Encadrant', annee: 'Année', filiere: 'Filière' };
    return Object.keys(lib).filter((k) => criteres[k]).map((k) => ({ champ: k, texte: `${lib[k]} : ${criteres[k]}` }));
  }, [criteres]);

  const { resultats, total } = donnees;
  const debut = total === 0 ? 0 : (page - 1) * PAR_PAGE + 1;
  const fin = Math.min(page * PAR_PAGE, total);
  const nbPages = Math.max(1, Math.ceil(total / PAR_PAGE));

  const ouvrirPdf = (e, m) => {
    e.stopPropagation();
    if (onOuvrirPdf) onOuvrirPdf(m);
    else if (m.pdf_url) window.open(m.pdf_url, '_blank', 'noopener');
  };

  return (
    <div className="p6-layout">
      <Sidebar
        utilisateur={session?.utilisateur}
        compteurs={session?.compteurs}
        actif="catalogue"
        onNavigate={onNavigate}
        onLogout={onLogout}
        onProfil={() => onNavigate('profil')}
        ouvert={menuOuvert}
        onFermer={() => setMenuOuvert(false)}
      />

      <main className="p6-main">
        <button type="button" className="p6-burger" onClick={() => setMenuOuvert(true)} aria-label="Ouvrir le menu">
          <Icon name="menu" size={20} />
        </button>

        <header className="p6-header">
          <div>
            <div className="p6-breadcrumb">Catalogue</div>
            <h1 className="p6-title">Rechercher un mémoire</h1>
            <p className="p6-subtitle">Recherchez par thème, auteur, encadrant, année, filière ou mot-clé.</p>
          </div>
          <button type="button" className="p6-btn p6-btn--outline p6-btn--lg" onClick={() => onNavigate('recherche-page')}>
            <Icon name="scanSearch" size={18} />
            Recherche par page
          </button>
        </header>

        <form className="p6-card p6-search" onSubmit={soumettre} role="search">
          <div className="p6-search-row">
            <label className="p6-search-input">
              <Icon name="search" size={20} />
              <input
                type="search"
                placeholder="Thème, mot-clé…"
                value={saisie.mot_cle}
                onChange={(e) => setSaisie({ ...saisie, mot_cle: e.target.value })}
                aria-label="Mot-clé"
              />
            </label>
            <button type="submit" className="p6-btn p6-btn--primary">Rechercher</button>
          </div>

          <div className="p6-filters">
            <label className="p6-field">
              <span>Auteur</span>
              <input
                type="text"
                placeholder="Nom de l'auteur"
                value={saisie.auteur}
                onChange={(e) => setSaisie({ ...saisie, auteur: e.target.value })}
              />
            </label>
            <label className="p6-field">
              <span>Encadrant</span>
              <select value={saisie.encadrant} onChange={changerSelect('encadrant')}>
                <option value="">Tous les encadrants</option>
                {listes.encadrants.map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            <label className="p6-field">
              <span>Année</span>
              <select value={saisie.annee} onChange={changerSelect('annee')}>
                <option value="">Toutes les années</option>
                {listes.annees.map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            <label className="p6-field">
              <span>Filière</span>
              <select value={saisie.filiere} onChange={changerSelect('filiere')}>
                <option value="">Toutes les filières</option>
                {listes.filieres.map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
          </div>

          {puces.length > 0 && (
            <div className="p6-active">
              <span className="p6-active-label">Filtres actifs :</span>
              {puces.map((p) => (
                <span className="p6-chip" key={p.champ}>
                  {p.texte}
                  <button type="button" onClick={() => retirer(p.champ)} aria-label={`Retirer ${p.texte}`}>
                    <Icon name="x" size={13} strokeWidth={2.25} />
                  </button>
                </span>
              ))}
              <button type="button" className="p6-link" onClick={toutEffacer}>Effacer les filtres</button>
            </div>
          )}
        </form>

        <div className="p6-results-bar">
          <div className="p6-count" aria-live="polite">
            <strong>{total}</strong> résultat{total > 1 ? 's' : ''}
          </div>
          <button type="button" className="p6-btn p6-btn--outline" onClick={() => exporterCsv(resultats)} disabled={!resultats.length}>
            <Icon name="download" size={17} />
            Exporter la liste (CSV)
          </button>
        </div>

        <div className={`p6-card p6-table-wrap ${chargement ? 'is-loading' : ''}`}>
          {erreur ? (
            <div className="p6-empty">{erreur}</div>
          ) : resultats.length === 0 && !chargement ? (
            <div className="p6-empty">
              Aucun mémoire ne correspond à votre recherche.
              <button type="button" className="p6-link" onClick={toutEffacer}>Effacer les filtres</button>
            </div>
          ) : (
            <table className="p6-table">
              <thead>
                <tr>
                  <th className="c-theme">Thème</th>
                  <th className="c-auteurs">Auteurs</th>
                  <th className="c-enc">Encadrants</th>
                  <th className="c-annee">Année</th>
                  <th className="c-resume">Résumé</th>
                  <th className="c-pdf">PDF</th>
                </tr>
              </thead>
              <tbody>
                {resultats.map((m) => (
                  <tr
                    key={m.id}
                    tabIndex={0}
                    onClick={() => onOuvrirFiche(m)}
                    onKeyDown={(e) => { if (e.key === 'Enter') onOuvrirFiche(m); }}
                  >
                    <td className="c-theme" data-label="Thème">
                      <div className="p6-theme">{m.theme}</div>
                      <div className="p6-filiere">{m.filiere}</div>
                    </td>
                    <td className="c-auteurs" data-label="Auteurs">{m.auteurs.join(', ')}</td>
                    <td className="c-enc" data-label="Encadrants">{m.encadrants.join(', ')}</td>
                    <td className="c-annee" data-label="Année">{m.annee}</td>
                    <td className="c-resume" data-label="Résumé"><div className="p6-resume">{m.resume || '—'}</div></td>
                    <td className="c-pdf">
                      <button type="button" className="p6-btn p6-btn--outline p6-btn--pdf" onClick={(e) => ouvrirPdf(e, m)} disabled={!m.pdf_url}>
                        <Icon name="fileText" size={16} />
                        PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <footer className="p6-pagination">
          <span>Affichage {debut}–{fin} sur {total}</span>
          <div className="p6-pages">
            <button type="button" className="p6-btn p6-btn--outline p6-btn--icon" onClick={() => setPage((p) => p - 1)} disabled={page <= 1} aria-label="Page précédente">
              <Icon name="chevronLeft" size={18} />
            </button>
            <button type="button" className="p6-btn p6-btn--outline p6-btn--icon" onClick={() => setPage((p) => p + 1)} disabled={page >= nbPages} aria-label="Page suivante">
              <Icon name="chevronRight" size={18} />
            </button>
          </div>
        </footer>
      </main>
    </div>
  );
}
