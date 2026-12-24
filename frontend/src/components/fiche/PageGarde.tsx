import { ImageOff, ZoomIn, ZoomOut } from "lucide-react";
import { useState } from "react";
import type { ChampFiche, Zone } from "../../api/memoires";
import s from "./fiche.module.css";

const ZOOMS = [0.75, 1, 1.25, 1.5, 2];

export type ZoneAffichee = { cle: ChampFiche; libelle: string; zone: Zone | null; actif: boolean };

type Props = { url?: string | null; zones?: ZoneAffichee[]; legende?: string | null; chargement?: boolean; vide?: string };

/** Page de garde avec zoom et zones lues automatiquement. */
export function PageGarde({ url, zones = [], legende, chargement, vide }: Props) {
  const [niveau, setNiveau] = useState(1);
  const zoom = ZOOMS[niveau];

  return (
    <section className={`${s.carte} ${s.carteGarde}`} aria-labelledby="titre-page-garde">
      <div className={s.carteTitre}>
        <h2 id="titre-page-garde" className={s.titreGarde}>Page de garde</h2>
        <div className={s.outils}>
          <button type="button" className={`${s.btn} ${s.btnContour} ${s.btnIcone}`} onClick={() => setNiveau((n) => n - 1)}
            disabled={!url || niveau === 0} aria-label="Dézoomer">
            <ZoomOut size={18} aria-hidden />
          </button>
          <span className={s.zoom} aria-live="polite">{Math.round(zoom * 100)} %</span>
          <button type="button" className={`${s.btn} ${s.btnContour} ${s.btnIcone}`} onClick={() => setNiveau((n) => n + 1)}
            disabled={!url || niveau === ZOOMS.length - 1} aria-label="Zoomer">
            <ZoomIn size={18} aria-hidden />
          </button>
        </div>
      </div>

      <div className={s.cadre}>
        {chargement && <div className={`${s.squelette} ${s.squeletteGarde}`} aria-hidden />}
        {!chargement && !url && (
          <div className={s.videGarde}>
            <ImageOff size={28} aria-hidden />
            <p>{vide ?? "Aucune page de garde disponible."}</p>
          </div>
        )}
        {!chargement && url && (
          <div className={s.feuille} style={{ width: `${zoom * 100}%` }}>
            <img src={url} alt="Page de garde du mémoire" className={s.image} />
            {zones.map(({ cle, libelle, zone, actif }) =>
              zone && (
                <div key={cle} className={`${s.zone} ${actif ? s.zoneActive : ""}`} aria-hidden
                  style={{ left: `${zone[0] * 100}%`, top: `${zone[1] * 100}%`, width: `${zone[2] * 100}%`, height: `${zone[3] * 100}%` }}>
                  <span className={s.etiquette}>{libelle}</span>
                </div>
              ))}
          </div>
        )}
      </div>
      {legende && <p className={s.note}>{legende}</p>}
    </section>
  );
}
