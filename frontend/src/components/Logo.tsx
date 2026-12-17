type Props = { size?: number };

/** Pictogramme MNEMIA (M en volume + facette orange). Remplaçable par le SVG officiel. */
export function LogoMark({ size = 30 }: Props) {
  return (
    <svg width={size} height={size * 0.9} viewBox="0 0 64 58" role="img" aria-label="MNEMIA" fill="none">
      <path d="M22 50 L22 30 L46 12 V42 Z" fill="#e5a17e" />
      <path d="M33 26 L41 20 V38 L33 42 Z" fill="#fff" opacity=".7" />
      <path d="M6 44V10l12-5 14 14L46 5l12 5v34l-12 5-14-13-14 13z" stroke="#24423b" strokeWidth="6" strokeLinejoin="round" />
    </svg>
  );
}
