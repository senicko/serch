import { useEffect, useRef, useState, type ReactNode } from "react";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";

import { Spinner } from "@/components/ui/spinner";

/** A marked rectangle, with edges as fractions of the page size from the top left corner. */
export interface PdfHighlight {
  /** Number of the page, starting at 1. */
  pageNumber: number;
  left: number;
  top: number;
  right: number;
  bottom: number;
}

interface PdfPagesProps {
  file: Blob;
  highlights: PdfHighlight[];
  /** Shown instead of the pages if the file cannot be displayed. */
  fallback: ReactNode;
}

/** Shows the pages of a PDF that have highlights, scrolled to the first highlight. */
export function PdfPages({ file, highlights, fallback }: PdfPagesProps) {
  const [pdf, setPdf] = useState<PDFDocumentProxy>();
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    let isCurrent = true;
    // PDF.js is large, so it loads only when a PDF is shown.
    const opening = import("@/lib/pdf").then(({ openPdf }) => openPdf(file));

    const show = async () => {
      try {
        const openedPdf = await opening;

        if (isCurrent) {
          setPdf(openedPdf);
        }
      } catch {
        if (isCurrent) {
          setHasFailed(true);
        }
      }
    };

    void show();

    return () => {
      isCurrent = false;
      void opening.then(
        (openedPdf) => openedPdf.loadingTask.destroy(),
        () => undefined
      );
    };
  }, [file]);

  const pageNumbers = [
    ...new Set(highlights.map(({ pageNumber }) => pageNumber)),
  ].toSorted((a, b) => a - b);

  if (hasFailed) {
    return fallback;
  }

  if (!pdf) {
    return <Spinner aria-label="Loading the page" className="mx-auto" />;
  }

  return (
    <div className="flex flex-col gap-4">
      {pageNumbers.map((pageNumber, index) => (
        <PdfPage
          key={pageNumber}
          pdf={pdf}
          pageNumber={pageNumber}
          highlights={highlights.filter(
            (highlight) => highlight.pageNumber === pageNumber
          )}
          isScrolledTo={index === 0}
          onError={() => setHasFailed(true)}
        />
      ))}
    </div>
  );
}

interface PdfPageProps {
  pdf: PDFDocumentProxy;
  pageNumber: number;
  highlights: PdfHighlight[];
  /** Whether to scroll to the first highlight once the page has its size. */
  isScrolledTo: boolean;
  onError: () => void;
}

function PdfPage({
  pdf,
  pageNumber,
  highlights,
  isScrolledTo,
  onError,
}: PdfPageProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const firstHighlightRef = useRef<HTMLDivElement>(null);
  const onErrorRef = useRef(onError);

  useEffect(() => {
    onErrorRef.current = onError;
  });

  useEffect(() => {
    let isCurrent = true;
    let renderTask: RenderTask | undefined;

    const render = async () => {
      try {
        const page = await pdf.getPage(pageNumber);
        const canvas = canvasRef.current;

        if (!isCurrent || !canvas) {
          return;
        }

        const { width } = page.getViewport({ scale: 1 });
        const viewport = page.getViewport({
          scale: (canvas.clientWidth / width) * window.devicePixelRatio,
        });

        canvas.width = Math.floor(viewport.width);
        canvas.height = Math.floor(viewport.height);

        if (isScrolledTo) {
          firstHighlightRef.current?.scrollIntoView({ block: "center" });
        }

        renderTask = page.render({ canvas, viewport });
        await renderTask.promise;
      } catch {
        // Rendering also ends with an error when it is cancelled below.
        if (isCurrent) {
          onErrorRef.current();
        }
      }
    };

    void render();

    return () => {
      isCurrent = false;
      renderTask?.cancel();
    };
  }, [pdf, pageNumber, isScrolledTo]);

  return (
    <div className="relative overflow-hidden rounded-md border">
      <canvas
        ref={canvasRef}
        role="img"
        aria-label={`Page ${pageNumber}`}
        className="block w-full"
      />
      {highlights.map(({ left, top, right, bottom }, index) => (
        <div
          key={`${left} ${top} ${right} ${bottom}`}
          ref={index === 0 ? firstHighlightRef : undefined}
          className="absolute rounded-xs bg-destructive/15 mix-blend-multiply"
          style={{
            left: toPercent(left),
            top: toPercent(top),
            width: toPercent(right - left),
            height: toPercent(bottom - top),
          }}
        />
      ))}
    </div>
  );
}

const toPercent = (fraction: number) => `${fraction * 100}%`;
