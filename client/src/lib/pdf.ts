import {
  getDocument,
  GlobalWorkerOptions,
  type PDFDocumentProxy,
} from "pdfjs-dist";
// oxlint-disable-next-line import/default -- Vite exports the URL because of the query.
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

GlobalWorkerOptions.workerSrc = workerUrl;

/** Fonts, character maps and image decoders that some PDFs need, by their path. */
const ASSET_URLS = import.meta.glob<string>(
  "/node_modules/pdfjs-dist/{cmaps,standard_fonts,wasm}/*.{bcmap,pfb,ttf,wasm}",
  { query: "?url&no-inline", import: "default", eager: true }
);

/** Loads the assets of PDF.js from where the build has put them. */
class AssetFactory {
  async fetch({ filename }: { filename: string }): Promise<Uint8Array> {
    const path = Object.keys(ASSET_URLS).find((key) =>
      key.endsWith(`/${filename}`)
    );

    if (path === undefined) {
      throw new Error(`PDF.js has no asset called ${filename}.`);
    }

    const response = await fetch(ASSET_URLS[path]);

    if (!response.ok) {
      throw new Error(`The asset ${filename} could not be loaded.`);
    }

    return new Uint8Array(await response.arrayBuffer());
  }
}

/**
 * Opens a PDF for rendering. Call `loadingTask.destroy()` on the result to free its memory.
 *
 * @throws Error if the file is not a readable PDF.
 */
export async function openPdf(file: Blob): Promise<PDFDocumentProxy> {
  return getDocument({
    data: await file.arrayBuffer(),
    BinaryDataFactory: AssetFactory,
    useWorkerFetch: false,
  }).promise;
}
