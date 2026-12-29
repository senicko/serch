import { api } from "@/integrations/api";

/** A rectangle on a page, with edges as fractions of the page size from the top left corner. */
export interface Region {
  /** Number of the page, starting at 1. */
  page_number: number;
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/** A piece of a document that an answer can cite. */
export interface Chunk {
  id: string;
  document_id: string;
  file_name: string;
  /** The section that contains the chunk, after the sections around it. */
  headings: string[];
  text: string;
  /** Where the text is on the pages. */
  regions: Region[];
}

/** Returns the ID of the document that a chunk belongs to. */
export const getChunkDocumentId = (chunkId: string) =>
  chunkId.slice(0, chunkId.lastIndexOf("-"));

export const getChunk = (chunkId: string) =>
  api
    .request<{ chunk: Chunk }>("GET", `/chunks/${chunkId}`)
    .then((answer) => answer.chunk);

/** Downloads the PDF of a document straight from the file storage, without the session cookie. */
export async function downloadDocument(documentId: string): Promise<Blob> {
  const { url } = await api.request<{ url: string }>(
    "GET",
    `/documents/${documentId}/file`
  );

  const response = await fetch(url, { method: "GET", credentials: "omit" });

  if (!response.ok) {
    throw new Error("The file could not be downloaded.");
  }

  return response.blob();
}
