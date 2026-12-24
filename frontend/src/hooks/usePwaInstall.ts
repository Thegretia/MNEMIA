import { useCallback, useEffect, useState } from "react";

type BIPEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
let deferred: BIPEvent | null = null;

if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferred = e as BIPEvent; });
  window.addEventListener("appinstalled", () => { deferred = null; });
}

export function usePwaInstall() {
  const [canInstall, setCan] = useState(!!deferred);
  useEffect(() => {
    const h = (e: Event) => { e.preventDefault(); deferred = e as BIPEvent; setCan(true); };
    window.addEventListener("beforeinstallprompt", h);
    return () => window.removeEventListener("beforeinstallprompt", h);
  }, []);
  const install = useCallback(async () => {
    if (!deferred) return;
    await deferred.prompt();
    await deferred.userChoice;
    deferred = null;
    setCan(false);
  }, []);
  return { canInstall, install };
}
