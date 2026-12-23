import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

/** Rendu de la première page d'un PDF en image (page de garde lors d'une saisie manuelle). pdfjs est chargé à la demande. */
// pdfjs-dist 6 n'a plus de chemin `eval` / `new Function` (vérifié dans build/*.mjs) : l'ancienne option
// `isEvalSupported: false` n'existe plus, et le type DocumentInitParameters la refuse.
export async function premierePageEnImage(fichier: File, largeur = 900): Promise<string> {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

  const chargement = pdfjs.getDocument({ data: await fichier.arrayBuffer() });
  try {
    const doc = await chargement.promise;
    const page = await doc.getPage(1);
    const viewport = page.getViewport({ scale: largeur / page.getViewport({ scale: 1 }).width });
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(viewport.width);
    canvas.height = Math.round(viewport.height);
    await page.render({ canvas, viewport }).promise;
    return canvas.toDataURL("image/png");
  } finally {
    await chargement.destroy();
  }
}
