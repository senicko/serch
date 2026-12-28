import { useState } from "react";

import { Markdown } from "@/components/markdown";

import { getCitedChunkId, linkCitations } from "../citations";
import { CitationSheet } from "./citation-sheet";

interface CitedMarkdownProps {
  /** Markdown as an agent wrote it, including partial Markdown that is still streaming in. */
  markdown: string;
  /** IDs of the chunks that the text cites. */
  citations?: string[];
}

/** Shows a text of an agent with citations that open the cited place. */
export function CitedMarkdown({ markdown, citations }: CitedMarkdownProps) {
  /** Stays set while the sheet closes, so that its content does not disappear first. */
  const [chunkId, setChunkId] = useState<string>();
  const [isOpen, setIsOpen] = useState(false);

  const handleAppLink = (url: string) => {
    const citedChunkId = getCitedChunkId(url);

    if (citedChunkId !== undefined) {
      setChunkId(citedChunkId);
      setIsOpen(true);
    }
  };

  return (
    <>
      <Markdown
        markdown={linkCitations(markdown, citations ?? [])}
        onAppLink={handleAppLink}
      />
      {chunkId !== undefined && (
        <CitationSheet
          chunkId={chunkId}
          isOpen={isOpen}
          onOpenChange={setIsOpen}
        />
      )}
    </>
  );
}
