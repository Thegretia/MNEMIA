import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { IconCheck, IconX, IconXCircle } from "./Icon";

type T = { id: number; text: string; kind: "ok" | "error" };
const Ctx = createContext<(text: string, kind?: T["kind"]) => void>(() => {});
export const useToast = () => useContext(Ctx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<T[]>([]);
  const minuteries = useRef(new Set<ReturnType<typeof setTimeout>>());
  useEffect(() => {
    const toutes = minuteries.current;
    return () => { toutes.forEach(clearTimeout); toutes.clear(); };
  }, []);
  const push = useCallback((text: string, kind: T["kind"] = "ok") => {
    const id = Date.now() + Math.random();
    setItems((l) => [...l, { id, text, kind }]);
    const m = setTimeout(() => {
      minuteries.current.delete(m);
      setItems((l) => l.filter((t) => t.id !== id));
    }, 6000);
    minuteries.current.add(m);
  }, []);
  return (
    <Ctx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast ${t.kind === "error" ? "toast--error" : ""}`}>
            {t.kind === "error" ? <IconXCircle size={18} /> : <IconCheck size={18} />}
            <span>{t.text}</span>
            <button aria-label="Fermer" onClick={() => setItems((l) => l.filter((x) => x.id !== t.id))}><IconX size={16} /></button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}
