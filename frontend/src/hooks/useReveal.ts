import { useEffect, useRef } from "react";

/**
 * Animations au défilement : chaque élément portant l'attribut data-reveal reçoit
 * data-visible="true" la première fois qu'il entre à l'écran.
 * Les effets sont décrits dans styles/landing.css.
 */
export function useReveal<T extends HTMLElement>(active: boolean) {
  const container = useRef<T>(null);

  useEffect(() => {
    if (!active || !container.current) return undefined;
    const elements = container.current.querySelectorAll<HTMLElement>("[data-reveal]");

    if (!("IntersectionObserver" in window)) {
      elements.forEach((el) => { el.dataset.visible = "true"; });
      return undefined;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          (entry.target as HTMLElement).dataset.visible = "true";
          observer.unobserve(entry.target);
        });
      },
      { threshold: 0.15, rootMargin: "0px 0px -8% 0px" },
    );
    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [active]);

  return container;
}
