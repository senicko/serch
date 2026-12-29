import {
  getDocument,
  GlobalWorkerOptions,
  type PDFDocumentProxy,
} from "pdfjs-dist";
// oxlint-disable-next-line import/default -- Vite exports the URL because of the query.
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import {
  EventBus,
  LinkTarget,
  PDFLinkService,
  PDFViewer,
} from "pdfjs-dist/web/pdf_viewer.mjs";

import "./pdf.css";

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
    // Draws with the GPU, which is off by default.
    enableHWA: true,
  }).promise;
}

/**
 * Shows a PDF as a column of pages, as wide as the container.
 *
 * @param container An absolutely positioned element that scrolls and contains one empty element.
 * @param onScaleChange Receives the zoom whenever it changes, where 1 is the real size.
 */
export function createPdfViewer(
  container: HTMLDivElement,
  pdf: PDFDocumentProxy,
  onScaleChange: (scale: number) => void
): PDFViewer {
  const eventBus = new EventBus();
  const linkService = new PDFLinkService({
    eventBus,
    externalLinkTarget: LinkTarget.BLANK,
  });
  const viewer = new PDFViewer({
    container,
    eventBus,
    linkService,
    removePageBorders: true,
  });

  linkService.setViewer(viewer);
  eventBus.on("scalechanging", ({ scale }: { scale: number }) =>
    onScaleChange(scale)
  );
  eventBus.on("pagesinit", () => {
    viewer.currentScaleValue = "page-width";
  });
  viewer.setDocument(pdf);
  linkService.setDocument(pdf);

  return viewer;
}

export type { PDFViewer };
