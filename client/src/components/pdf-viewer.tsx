import { useEffect, useRef, useState, type ReactNode } from "react";
import { ZoomInIcon, ZoomOutIcon } from "lucide-react";

import { TopFade } from "@/components/top-fade";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import type { PDFViewer } from "@/lib/pdf";

/** A marked rectangle, with edges as fractions of the page size from the top left corner. */
export interface PdfHighlight {
  /** Number of the page, starting at 1. */
  pageNumber: number;
  left: number;
  top: number;
  right: number;
  bottom: number;
}

interface PdfViewerProps {
  file: Blob;
  /** The first one is scrolled into view. */
  highlights: PdfHighlight[];
  /** Another value scrolls to the first highlight again. */
  scrollKey?: number;
  /** Shown instead of the PDF if it cannot be displayed. */
  fallback: ReactNode;
}

/** The zoom of PDF.js at which a page is as wide as the viewer. */
const FIT_WIDTH = "page-width";

/** How long a page stays blurred while its size keeps changing. */
const DRAWING_DELAY_MS = 300;

/** How long the viewer keeps its size before its pages count as resized. */
const RESIZE_END_DELAY_MS = 150;

/** Shows a whole PDF that can be scrolled and zoomed. */
export function PdfViewer({
  file,
  highlights,
  scrollKey,
  fallback,
}: PdfViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [viewer, setViewer] = useState<PDFViewer>();
  const [scale, setScale] = useState<number>();
  const [hasFailed, setHasFailed] = useState(false);

  useEffect(() => {
    let isCurrent = true;
    let closePdf = () => {};

    const open = async () => {
      try {
        // PDF.js is large, so it loads only when a PDF is shown.
        const { createPdfViewer, openPdf } = await import("@/lib/pdf");
        const pdf = await openPdf(file);

        closePdf = () => void pdf.loadingTask.destroy();

        if (!isCurrent || !containerRef.current) {
          closePdf();
          return;
        }

        const createdViewer = createPdfViewer(
          containerRef.current,
          pdf,
          setScale
        );

        closePdf = () => {
          createdViewer.setDocument(null);
          void pdf.loadingTask.destroy();
        };

        await createdViewer.pagesPromise;

        if (isCurrent) {
          setViewer(createdViewer);
        }
      } catch {
        if (isCurrent) {
          setHasFailed(true);
        }
      }
    };

    void open();

    return () => {
      isCurrent = false;
      setViewer(undefined);
      closePdf();
    };
  }, [file]);

  useEffect(() => {
    if (!viewer) {
      return;
    }

    const draw = () => drawHighlights(viewer, highlights);

    draw();
    scrollToHighlight(viewer, highlights[0]);
    // A page loses its highlights when it is drawn again.
    viewer.eventBus.on("pagerendered", draw);

    return () => viewer.eventBus.off("pagerendered", draw);
    // oxlint-disable-next-line react/exhaustive-effect-dependencies -- Opening the same citation again scrolls back to it.
  }, [viewer, highlights, scrollKey]);

  useEffect(() => {
    const container = containerRef.current;

    if (!viewer || !container) {
      return;
    }

    let resizeEndTimer: number | undefined;
    let isFitted = false;

    const handleResizeEnd = () => {
      resizeEndTimer = undefined;

      if (isFitted) {
        fitWidth(viewer);
      }

      viewer.update();
    };

    const resizeObserver = new ResizeObserver(([{ contentRect }]) => {
      if (contentRect.width === 0) {
        return;
      }

      if (resizeEndTimer === undefined) {
        isFitted = viewer.currentScaleValue === FIT_WIDTH;
      }

      if (isFitted) {
        stretchToWidth(viewer, contentRect.width);
      }

      window.clearTimeout(resizeEndTimer);
      resizeEndTimer = window.setTimeout(handleResizeEnd, RESIZE_END_DELAY_MS);
    });

    // Browsers report a pinch on a trackpad as the wheel with the Control key.
    const handleWheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.metaKey) {
        event.preventDefault();
        viewer.updateScale({
          scaleFactor: Math.exp(-event.deltaY / 100),
          origin: [event.clientX, event.clientY],
          drawingDelay: DRAWING_DELAY_MS,
        });
      }
    };

    resizeObserver.observe(container);
    container.addEventListener("wheel", handleWheel, { passive: false });

    return () => {
      resizeObserver.disconnect();
      window.clearTimeout(resizeEndTimer);
      container.removeEventListener("wheel", handleWheel);
    };
  }, [viewer]);

  if (hasFailed) {
    return <div className="h-full overflow-y-auto p-4">{fallback}</div>;
  }

  return (
    <div className="relative h-full bg-muted">
      <div
        ref={containerRef}
        // oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- The keyboard scrolls only an element with the focus.
        tabIndex={0}
        role="region"
        aria-label="PDF pages"
        className="absolute inset-0 overflow-auto outline-none"
      >
        <div className="pdfViewer" />
      </div>
      <TopFade />
      {!viewer && (
        <Spinner
          aria-label="Loading the PDF"
          className="absolute inset-x-0 top-4 mx-auto"
        />
      )}
      {viewer && scale !== undefined && (
        <div className="absolute right-4 bottom-4 flex items-center rounded-lg border bg-card p-0.5 shadow-sm">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Zoom out"
            onClick={() => viewer.decreaseScale()}
          >
            <ZoomOutIcon />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            title="Fit to width"
            className="w-14 tabular-nums"
            onClick={() => fitWidth(viewer)}
          >
            {Math.round(scale * 100)}%
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label="Zoom in"
            onClick={() => viewer.increaseScale()}
          >
            <ZoomInIcon />
          </Button>
        </div>
      )}
    </div>
  );
}

function fitWidth(viewer: PDFViewer) {
  viewer.currentScaleValue = FIT_WIDTH;
}

/** Scales the pages to about a width without drawing them again, which is fast but blurred. */
function stretchToWidth(viewer: PDFViewer, width: number) {
  const page = viewer.getPageView(viewer.currentPageNumber - 1);

  viewer.updateScale({
    scaleFactor: width / page.width,
    drawingDelay: DRAWING_DELAY_MS,
  });
}

const HIGHLIGHT_CLASS_NAME =
  "pdf-highlight pointer-events-none absolute rounded-xs bg-destructive/15 mix-blend-multiply";

/** Marks the given rectangles on the pages and removes earlier marks. */
function drawHighlights(viewer: PDFViewer, highlights: PdfHighlight[]) {
  for (const element of viewer.container.querySelectorAll(".pdf-highlight")) {
    element.remove();
  }

  for (const { pageNumber, left, top, right, bottom } of highlights) {
    const element = document.createElement("div");

    element.className = HIGHLIGHT_CLASS_NAME;
    element.style.left = toPercent(left);
    element.style.top = toPercent(top);
    element.style.width = toPercent(right - left);
    element.style.height = toPercent(bottom - top);
    getPageElement(viewer, pageNumber)?.append(element);
  }
}

/** Moves a highlight to the upper part of the visible area. */
function scrollToHighlight(
  viewer: PDFViewer,
  highlight: PdfHighlight | undefined
) {
  const page = highlight && getPageElement(viewer, highlight.pageNumber);

  if (page) {
    viewer.container.scrollTop =
      page.offsetTop +
      highlight.top * page.clientHeight -
      viewer.container.clientHeight / 4;
  }
}

function getPageElement(
  viewer: PDFViewer,
  pageNumber: number
): HTMLDivElement | undefined {
  return viewer.getPageView(pageNumber - 1)?.div;
}

const toPercent = (fraction: number) => `${fraction * 100}%`;
