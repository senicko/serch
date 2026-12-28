const CITATION_SCHEME = "citation:";

/** Matches the ends of one or more chunk IDs in square brackets, with the space before them. */
const CITED_IDS =
  /[ \t]*\[\s*([0-9a-f]{8}-\d+(?:\s*[,;]\s*[0-9a-f]{8}-\d+)*)\s*\]/g;

/** Matches the beginning of a citation at the end of a text that is still being written. */
const UNFINISHED_CITATION = /[ \t]*\[[0-9a-f]{0,8}(?:-[0-9a-f,;\s-]*)?$/;

/**
 * Turns the chunk IDs in a text into numbered links, and removes those that are not citations.
 *
 * @param text Markdown as an agent wrote it.
 * @param citations IDs of the chunks that the text cites, in the order of their numbers.
 */
export function linkCitations(text: string, citations: string[]): string {
  return text
    .replace(CITED_IDS, (_, shortIds: string) => {
      const links = shortIds.split(/[,;]/).flatMap((shortId) => {
        const index = citations.findIndex((id) => id.endsWith(shortId.trim()));

        return index === -1
          ? []
          : [`[[${index + 1}]](${CITATION_SCHEME}${citations[index]})`];
      });

      return links.length > 0 ? ` ${links.join("")}` : "";
    })
    .replace(UNFINISHED_CITATION, "");
}

/** Returns the chunk ID in a link made by `linkCitations`, or undefined for any other link. */
export function getCitedChunkId(url: string): string | undefined {
  return url.startsWith(CITATION_SCHEME)
    ? url.slice(CITATION_SCHEME.length)
    : undefined;
}
