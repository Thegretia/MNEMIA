// Rendu de la première page d'un PDF en image (aperçu de la page de garde
// lors d'une saisie manuelle). pdfjs n'est chargé qu'à la demande.
export async function premierePageEnImage(fichier, largeur = 900) {
  const pdfjs = await import('pdfjs-dist')
  pdfjs.GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url).toString()

  const document = await pdfjs.getDocument({ data: await fichier.arrayBuffer() }).promise
  try {
    const page = await document.getPage(1)
    const base = page.getViewport({ scale: 1 })
    const viewport = page.getViewport({ scale: largeur / base.width })
    const canvas = window.document.createElement('canvas')
    canvas.width = Math.round(viewport.width)
    canvas.height = Math.round(viewport.height)
    await page.render({ canvas, viewport }).promise
    return canvas.toDataURL('image/png')
  } finally {
    document.destroy()
  }
}
