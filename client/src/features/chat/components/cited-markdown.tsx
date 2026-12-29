import { use } from "react";

import { Markdown } from "@/components/markdown";

import { getCitedChunkId, linkCitations } from "../citations";
import { OpenCitationContext } from "../open-citation-context";

interface CitedMarkdownProps {
  /** Markdown as an agent wrote it, including partial Markdown that is still streaming in. */
  markdown: string;
  /** IDs of the chunks that the text cites. */
  citations?: string[];
  /** Makes the text smaller and gray, for texts that are not the answer to the user. */
  isCompact?: boolean;
}

/** Shows a text of an agent with citations that open the cited place. */
export function CitedMarkdown({
  markdown,
  citations,
  isCompact,
}: CitedMarkdownProps) {
  const openCitation = use(OpenCitationContext);

  const handleAppLink = (url: string) => {
    const chunkId = getCitedChunkId(url);

    if (chunkId !== undefined) {
      openCitation(chunkId);
    }
  };

  return (
    <Markdown
      markdown={linkCitations(markdown, citations ?? [])}
      isCompact={isCompact}
      onAppLink={handleAppLink}
    />
  );
}
