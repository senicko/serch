import { useQuery } from "@tanstack/react-query";

import { PdfPages } from "@/components/pdf-pages";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { isNotFoundError } from "@/integrations/api";
import {
  chunkQueryOptions,
  documentFileQueryOptions,
} from "@/integrations/api/chunks/queries";
import type { Chunk } from "@/integrations/api/chunks/requests";

interface CitationSheetProps {
  chunkId: string;
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
}

/** Shows the place in a document that a citation refers to. */
export function CitationSheet({
  chunkId,
  isOpen,
  onOpenChange,
}: CitationSheetProps) {
  const { data: chunk, error, refetch } = useQuery(chunkQueryOptions(chunkId));

  return (
    <Sheet open={isOpen} onOpenChange={onOpenChange}>
      <SheetContent className="gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-3xl">
        <SheetHeader className="border-b pr-12">
          <SheetTitle className="truncate">
            {chunk?.file_name ?? "Citation"}
          </SheetTitle>
          {chunk && <SheetDescription>{formatPlace(chunk)}</SheetDescription>}
        </SheetHeader>
        <div className="flex-1 overflow-y-auto p-4">
          {chunk && <CitedPages key={chunk.id} chunk={chunk} />}
          {!chunk && !error && (
            <Spinner aria-label="Loading the citation" className="mx-auto" />
          )}
          {!chunk && error && (
            <div role="alert" className="flex items-center gap-2">
              {isNotFoundError(error) ? (
                "This document was deleted."
              ) : (
                <>
                  The citation could not be loaded.
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void refetch()}
                  >
                    Try again
                  </Button>
                </>
              )}
            </div>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}

/** Shows the cited text on its pages, or only the text if the PDF cannot be shown. */
function CitedPages({ chunk }: { chunk: Chunk }) {
  const { data: file, isError } = useQuery(
    documentFileQueryOptions(chunk.document_id)
  );

  const textOnly = (
    <div className="flex flex-col gap-3">
      <p role="alert" className="text-muted-foreground">
        The PDF could not be shown. This is the cited text.
      </p>
      <p className="whitespace-pre-wrap">{chunk.text}</p>
    </div>
  );

  if (isError) {
    return textOnly;
  }

  if (!file) {
    return <Spinner aria-label="Loading the PDF" className="mx-auto" />;
  }

  return (
    <PdfPages
      file={file}
      highlights={chunk.regions.map(({ page_number, ...edges }) => ({
        pageNumber: page_number,
        ...edges,
      }))}
      fallback={textOnly}
    />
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
