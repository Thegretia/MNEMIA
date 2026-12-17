import { useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { v1 } from "../../api/v1";

export function message(e: unknown) {
  if (e instanceof ApiError) {
    switch (e.status) {
      case 401:
        return "Session expirée. Reconnectez-vous.";
      case 403:
        return "Opération refusée. Vérifiez vos droits ou reconnectez-vous.";
      case 409:
        return "Cette valeur existe déjà ou son utilisation empêche cette modification.";
      case 422:
        return "Vérifiez les valeurs saisies.";
      case 0:
        return "Connexion interrompue. Vérifiez votre accès au réseau.";
    }
  }
  return "Le serveur n’a pas pu traiter la demande.";
}

export function useRead<T>(path: string | null) {
  const [revision, setRevision] = useState(0);
  const key = JSON.stringify([path, revision]);
  const [state, set] = useState<{ key: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!path) return;
    let active = true;
    v1<T>(path)
      .then((data) => {
        if (data == null) throw new Error();
        if (active) set({ key, data });
      })
      .catch((e) => {
        if (active) set({ key, error: message(e) });
      });
    return () => {
      active = false;
    };
  }, [path, key]);
  const result = state?.key === key ? state : undefined;
  const status =
    !path || result?.data ? null : result?.error ? (
      <div role="alert">
        {result.error}{" "}
        <button className="btn btn--outline btn--sm" onClick={() => setRevision((r) => r + 1)}>
          Réessayer
        </button>
      </div>
    ) : (
      <p role="status">Chargement…</p>
    );
  return { data: result?.data, status, reload: () => setRevision((r) => r + 1) };
}
