import { Component, type ErrorInfo, type ReactNode } from "react";

/** Évite l'écran blanc : une erreur imprévue d'un écran affiche un message et un lien de reprise. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { erreur: boolean }> {
  state = { erreur: false };

  static getDerivedStateFromError() {
    return { erreur: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Erreur d'affichage", error, info.componentStack);
  }

  render() {
    if (!this.state.erreur) return this.props.children;
    return (
      <main role="alert" style={{ maxWidth: 520, margin: "20vh auto", padding: 24, textAlign: "center" }}>
        <h1 style={{ fontSize: 22 }}>Une erreur est survenue</h1>
        <p>L'écran n'a pas pu s'afficher. Vos données ne sont pas perdues.</p>
        <p><a href="/">Revenir à l'accueil</a></p>
      </main>
    );
  }
}
