import { api, ApiError, csrfToken } from "./client";

/** Réponse de POST /api/v1/memoires/{id}/chat/messages (une question porte toujours sur un seul mémoire). */
export type ReponseAssistant = {
  sessionId: string;
  reponse: string;
  sources: { page: number; extrait: string }[];
};

type Brute = {
  session_id: string;
  answer: string;
  sources: { page_number: number; excerpt: string }[];
};

export const assistantApi = {
  poser: async (memoireId: string, question: string, sessionId: string | null, signal?: AbortSignal): Promise<ReponseAssistant> => {
    if (!csrfToken()) throw new ApiError(403, { code: "csrf", message: "Session à renouveler. Reconnectez-vous." });
    const brute = await api<Brute>(`/v1/memoires/${encodeURIComponent(memoireId)}/chat/messages`, {
      method: "POST",
      json: { question, session_id: sessionId },
      signal,
    });
    return {
      sessionId: brute.session_id,
      reponse: brute.answer,
      sources: (brute.sources ?? []).map((s) => ({ page: s.page_number, extrait: s.excerpt })),
    };
  },
};

/** Message lisible pour les refus attendus du service (mémoire non indexé, confidentiel, quota, modèle indisponible). */
export const messageAssistant = (err: unknown) =>
  err instanceof ApiError ? err.message : "L’assistant n’a pas pu répondre. Réessayez dans un instant.";
