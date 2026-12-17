import { useEffect, useState } from "react";

/** Au-delà de 900 px, le menu latéral de Sandra reste affiché (son CSS le passe en tiroir en dessous). */
const REQUETE = "(min-width: 901px)";

const correspond = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(REQUETE).matches;

export function useEcranLarge(): boolean {
  const [large, setLarge] = useState(correspond);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia(REQUETE);
    const suivre = () => setLarge(mq.matches);
    suivre();
    mq.addEventListener("change", suivre);
    return () => mq.removeEventListener("change", suivre);
  }, []);
  return large;
}
