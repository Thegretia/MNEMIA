import { useEffect, useRef, useState, type FormEvent } from "react";
import { Bot, FileText, Mic, Paperclip, Send, Square, X } from "lucide-react";
import { AppShell } from "../components/AppShell";
import { demoMode } from "../api/demo";
import { assistantApi, messageAssistant } from "../api/assistant";
import { catalogueApi, type Notice } from "../api/catalogue";
import styles from "./AssistantIA.module.css";

type Message = { id: number; role: "assistant" | "user"; text: string; files?: File[]; sources?: { page: number; extrait: string }[] };
const suggestions = [
  "Quels mémoires parlent d’intelligence artificielle ?",
  "Résume les travaux récents sur les réseaux récurrents.",
  "Aide-moi à trouver un mémoire par auteur ou par sujet.",
];

export default function AssistantIA() {
  const [messages, setMessages] = useState<Message[]>([{ id: 1, role: "assistant", text: "Bonjour. Je suis l’assistant MNEMIA. Je pourrai vous aider à explorer les mémoires et leurs informations." }]);
  const [draft, setDraft] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [recording, setRecording] = useState(false);
  const [notice, setNotice] = useState("");
  // Le service répond à propos d'un seul mémoire : on le choisit dans le catalogue avant de poser la question.
  const [recherche, setRecherche] = useState("");
  const [propositions, setPropositions] = useState<Notice[]>([]);
  const [memoire, setMemoire] = useState<Notice | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [attente, setAttente] = useState(false);
  const requete = useRef<AbortController | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const transcript = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight;
  }, [messages]);

  useEffect(() => {
    if (demoMode) return;
    const critere = recherche.trim();
    const minuterie = setTimeout(() => {
      const controle = new AbortController();
      catalogueApi
        .rechercher({ q: critere, annee: "", filiere: "" }, controle.signal)
        .then((r) => setPropositions(r.items.slice(0, 8)))
        .catch(() => setPropositions([]));
    }, 300);
    return () => clearTimeout(minuterie);
  }, [recherche]);

  useEffect(() => () => requete.current?.abort(), []);

  useEffect(() => () => {
    recorder.current?.state !== "inactive" && recorder.current?.stop();
    stream.current?.getTracks().forEach((track) => track.stop());
  }, []);

  async function envoyer(event?: FormEvent) {
    event?.preventDefault();
    if (attente) return;
    if (!draft.trim() && files.length === 0) return;
    const question = draft.trim() || "Peux-tu analyser les fichiers joints ?";
    const joined = files;
    const now = Date.now();
    if (demoMode) {
      setMessages((items) => [...items,
        { id: now, role: "user", text: question, files: joined },
        { id: now + 1, role: "assistant", text: "Merci. Ceci est une réponse de démonstration : le service IA et l’index des archives ne sont pas reliés en mode démo." },
      ]);
      setDraft("");
      setFiles([]);
      setNotice("");
      return;
    }
    if (!memoire) {
      setNotice("Choisissez d’abord le mémoire sur lequel porte votre question.");
      return;
    }
    if (joined.length) {
      setNotice("Les fichiers joints ne sont pas encore transmis à l’assistant : retirez-les ou envoyez la question seule.");
      return;
    }
    const controle = new AbortController();
    requete.current?.abort();
    requete.current = controle;
    setAttente(true);
    setNotice("");
    setMessages((items) => [...items, { id: now, role: "user", text: question }]);
    setDraft("");
    try {
      const r = await assistantApi.poser(memoire.id, question, sessionId, controle.signal);
      setSessionId(r.sessionId);
      setMessages((items) => [...items, { id: now + 1, role: "assistant", text: r.reponse, sources: r.sources }]);
    } catch (err) {
      if (controle.signal.aborted) return;
      setNotice(messageAssistant(err));
    } finally {
      if (requete.current === controle) setAttente(false);
    }
  }

  function choisir(notice: Notice | null) {
    // Une conversation appartient à un mémoire : changer de mémoire repart d'une conversation neuve.
    requete.current?.abort();
    setAttente(false);
    setMemoire(notice);
    setSessionId(null);
    setNotice("");
    setMessages((items) => items.slice(0, 1));
  }

  async function basculerMicro() {
    setNotice("");
    if (recorder.current?.state === "recording") {
      recorder.current.stop();
      setRecording(false);
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setNotice("L’enregistrement vocal n’est pas pris en charge par ce navigateur.");
      return;
    }
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.current = media;
      const instance = new MediaRecorder(media);
      const parts: BlobPart[] = [];
      instance.ondataavailable = (event) => { if (event.data.size) parts.push(event.data); };
      instance.onstop = () => {
        if (parts.length) {
          const clip = new File(parts, `message-vocal-${Date.now()}.webm`, { type: instance.mimeType || "audio/webm" });
          setFiles((current) => [...current, clip]);
        }
        media.getTracks().forEach((track) => track.stop());
        if (stream.current === media) stream.current = null;
      };
      recorder.current = instance;
      instance.start();
      setRecording(true);
    } catch {
      setNotice("Autorisez l’accès au microphone pour enregistrer un message vocal.");
    }
  }

  return (
    <AppShell title="Assistant IA">
      <div className={styles.page}>
        <header className={styles.header}>
          <span className={styles.icon}><Bot size={23} aria-hidden="true" /></span>
          <div><p className={styles.eyebrow}>Explorer les archives</p><h2>Assistant IA</h2><p>Posez une question sur les mémoires, ou joignez un document à votre demande.</p></div>
        </header>
        {!demoMode && (
          <div className={styles.backend}>
            {memoire ? (
              <p role="status">
                Mémoire interrogé : <strong>{memoire.theme}</strong>{" "}
                <button type="button" onClick={() => choisir(null)}>Changer</button>
              </p>
            ) : (
              <>
                <label htmlFor="assistant-memoire">Mémoire à interroger</label>
                <input id="assistant-memoire" type="search" value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Thème, auteur ou mot-clé" />
                <ul aria-label="Mémoires proposés">
                  {propositions.map((p) => (
                    <li key={p.id}><button type="button" onClick={() => choisir(p)}>{p.theme}{p.annee ? ` · ${p.annee}` : ""}</button></li>
                  ))}
                </ul>
              </>
            )}
          </div>
        )}
        {demoMode && <p className={styles.demo} role="status">Mode démo · les réponses sont fictives et ne consultent pas les archives.</p>}

        <section className={styles.chat} aria-label="Conversation avec l’assistant MNEMIA">
          <div className={styles.transcript} ref={transcript} aria-live="polite" aria-relevant="additions">
            {messages.map((message) => <article key={message.id} className={`${styles.message} ${message.role === "user" ? styles.userMessage : styles.assistantMessage}`}>
              {message.role === "assistant" && <span className={styles.messageIcon}><Bot size={17} aria-hidden="true" /></span>}
              <div className={styles.bubble}>
                <p>{message.text}</p>
                {!!message.sources?.length && <p className={styles.note}>Sources : {message.sources.map((source) => `page ${source.page}`).join(", ")}</p>}
                {!!message.files?.length && <ul className={styles.messageFiles}>{message.files.map((file, index) => <li key={`${file.name}-${index}`}><FileText size={14} aria-hidden="true" />{file.name}</li>)}</ul>}
              </div>
            </article>)}
          </div>

          {messages.length === 1 && <div className={styles.suggestions} aria-label="Suggestions de questions">
            {suggestions.map((suggestion) => <button key={suggestion} type="button" onClick={() => setDraft(suggestion)}>{suggestion}</button>)}
          </div>}

          <form className={styles.composer} onSubmit={envoyer}>
            {files.length > 0 && <ul className={styles.attachments} aria-label="Fichiers joints">{files.map((file, index) => <li key={`${file.name}-${index}`}><FileText size={14} /><span>{file.name}</span><button type="button" aria-label={`Retirer ${file.name}`} onClick={() => setFiles((current) => current.filter((_, i) => i !== index))}><X size={14} /></button></li>)}</ul>}
            <textarea aria-label="Votre message à l’assistant IA" placeholder="Écrivez votre question…" rows={2} value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); envoyer(); } }} />
            <div className={styles.composerActions}>
              <div className={styles.tools}>
                <input ref={input} type="file" className={styles.hidden} multiple accept=".pdf,.txt,.doc,.docx,.jpg,.jpeg,.png,application/pdf,text/plain,image/*" onChange={(event) => { setFiles((current) => [...current, ...Array.from(event.target.files ?? [])]); event.target.value = ""; }} />
                <button type="button" className={styles.tool} onClick={() => input.current?.click()}><Paperclip size={17} aria-hidden="true" /> Joindre</button>
                <button type="button" className={`${styles.tool} ${recording ? styles.recording : ""}`} onClick={() => void basculerMicro()} aria-pressed={recording}>{recording ? <Square size={16} aria-hidden="true" /> : <Mic size={17} aria-hidden="true" />}{recording ? "Arrêter" : "Vocal"}</button>
              </div>
              <button type="submit" className={styles.send} disabled={attente || (!draft.trim() && files.length === 0)}><Send size={17} aria-hidden="true" /> {attente ? "Réflexion…" : "Envoyer"}</button>
            </div>
            {notice && <p className={styles.notice} role="status">{notice}</p>}
          </form>
          <p className={styles.note}>Les réponses s’appuient sur les pages indexées du mémoire choisi. Les fichiers joints ne sont pas encore transmis.</p>
        </section>
      </div>
    </AppShell>
  );
}
