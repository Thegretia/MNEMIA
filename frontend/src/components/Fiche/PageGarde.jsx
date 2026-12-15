import { ImageOff, ZoomIn, ZoomOut } from 'lucide-react'
import { useState } from 'react'
import s from './Fiche.module.css'
import p from './PageGarde.module.css'

const ZOOMS = [0.75, 1, 1.25, 1.5, 2]

/**
 * Page de garde avec les zones lues automatiquement.
 * zones : [{ cle, libelle, zone: [x, y, l, h] en fraction de page, actif }]
 */
export default function PageGarde({ url, zones = [], legende, chargement, vide }) {
  const [niveau, setNiveau] = useState(1)
  const zoom = ZOOMS[niveau]

  return (
    <section className={`${s.carte} ${p.carte}`} aria-labelledby="titre-page-garde">
      <div className={s.carteTitre}>
        <h2 id="titre-page-garde" className={p.titre}>
          Page de garde
        </h2>
        <div className={p.outils}>
          <button
            type="button"
            className={`${s.btn} ${s.btnContour} ${s.btnIcone}`}
            onClick={() => setNiveau((n) => n - 1)}
            disabled={!url || niveau === 0}
            aria-label="Dézoomer"
          >
            <ZoomOut size={18} aria-hidden />
          </button>
          <span className={p.zoom} aria-live="polite">
            {Math.round(zoom * 100)} %
          </span>
          <button
            type="button"
            className={`${s.btn} ${s.btnContour} ${s.btnIcone}`}
            onClick={() => setNiveau((n) => n + 1)}
            disabled={!url || niveau === ZOOMS.length - 1}
            aria-label="Zoomer"
          >
            <ZoomIn size={18} aria-hidden />
          </button>
        </div>
      </div>

      <div className={p.cadre}>
        {chargement && <div className={`${s.squelette} ${p.squelette}`} aria-hidden />}
        {!chargement && !url && (
          <div className={p.vide}>
            <ImageOff size={28} aria-hidden />
            <p>{vide ?? 'Aucune page de garde disponible.'}</p>
          </div>
        )}
        {!chargement && url && (
          <div className={p.feuille} style={{ width: `${zoom * 100}%` }}>
            <img src={url} alt="Page de garde du mémoire" className={p.image} />
            {zones
              .filter((z) => z.zone)
              .map(({ cle, libelle, zone: [x, y, l, h], actif }) => (
                <div
                  key={cle}
                  className={`${p.zone} ${actif ? p.zoneActive : ''}`}
                  style={{ left: `${x * 100}%`, top: `${y * 100}%`, width: `${l * 100}%`, height: `${h * 100}%` }}
                  aria-hidden
                >
                  <span className={p.etiquette}>{libelle}</span>
                </div>
              ))}
          </div>
        )}
      </div>
      {legende && <p className={s.note}>{legende}</p>}
    </section>
  )
}
