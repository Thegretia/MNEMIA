import type { ReactNode } from "react";
import { IconClock, IconTick } from "./Icon";

export type StepItem = { title: string; detail: ReactNode; done: boolean };

export function Steps({ items }: { items: StepItem[] }) {
  return (
    <ol className="steps" style={{ listStyle: "none", margin: "26px 0 22px" }}>
      {items.map((s) => (
        <li key={s.title} className="step">
          <span className={`step__dot ${s.done ? "" : "step__dot--wait"}`}>{s.done ? <IconTick size={17} strokeWidth={3} /> : <IconClock size={17} />}</span>
          <div><div className="step__t">{s.title}</div><div className="step__d">{s.detail}</div></div>
        </li>
      ))}
    </ol>
  );
}

export const profileLabel = (p?: string) => (p === "enseignant" ? "Enseignant" : p === "etudiant" ? "Étudiant" : "Compte");
