import { useQuery } from "@tanstack/react-query";

import { LoadError } from "@/components/load-error";
import { PdfViewer } from "@/components/pdf-viewer";
import { Spinner } from "@/components/ui/spinner";
import { isNotFoundError } from "@/integrations/api";
import {
  chunkQueryOptions,
  documentFileQueryOptions,
} from "@/integrations/api/chunks/queries";
import type { Chunk } from "@/integrations/api/chunks/requests";

interface DocumentViewerProps {
  documentId: string;
  /** The place to mark and scroll to. */
  citation?: {
    chunkId: string;
    /** Another value scrolls to the place again. */
    openedAt: number;
  };
}

/** Shows the PDF of a document, with a cited place marked. */
export function DocumentViewer({ documentId, citation }: DocumentViewerProps) {
  const {
    data: file,
    error,
    refetch,
  } = useQuery(documentFileQueryOptions(documentId));
  const { data: chunk, isError: hasChunkFailed } = useQuery({
    ...chunkQueryOptions(citation?.chunkId ?? ""),
    enabled: citation !== undefined,
  });

  const highlights = (chunk?.regions ?? []).map(
    ({ page_number, left, top, right, bottom }) => ({
      pageNumber: page_number,
      left,
      top,
      right,
      bottom,
    })
  );

  if (error && isNotFoundError(error)) {
    return <LoadError message="This document was deleted." />;
  }

  if (error) {
    return chunk ? (
      <div className="h-full overflow-y-auto p-4">
        <CitedText chunk={chunk} />
      </div>
    ) : (
      <LoadError
        message="The PDF could not be loaded."
        onRetry={() => void refetch()}
      />
    );
  }

  if (!file) {
    return <Spinner aria-label="Loading the PDF" className="mx-auto mt-4" />;
  }

  return (
    <div className="flex h-full flex-col">
      {hasChunkFailed && (
        <LoadError message="The cited place could not be found." />
      )}
      <div className="min-h-0 flex-1">
        <PdfViewer
          file={file}
          highlights={highlights}
          scrollKey={citation?.openedAt}
          fallback={
            chunk ? (
              <CitedText chunk={chunk} />
            ) : (
              <p role="alert">The PDF could not be shown.</p>
            )
          }
        />
      </div>
    </div>
  );
}

/** Stands in for a PDF that cannot be shown. */
function CitedText({ chunk }: { chunk: Chunk }) {
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p role="alert" className="text-muted-foreground">
        The PDF could not be shown. This is the cited text.
      </p>
      <p className="font-medium">{formatPlace(chunk)}</p>
      <p className="whitespace-pre-wrap">{chunk.text}</p>
    </div>
  );
}

/** Returns the pages and the section of a chunk, such as `Pages 4 and 5 · 3 Method`. */
function formatPlace({ regions, headings }: Chunk): string {
  const pageNumbers = [
    ...new Set(regions.map(({ page_number }) => page_number)),
  ].toSorted((a, b) => a - b);

  const pages = `${pageNumbers.length === 1 ? "Page" : "Pages"} ${pageNumbers.join(" and ")}`;

  return [pages, headings.join(" › ")].filter(Boolean).join(" · ");
}
