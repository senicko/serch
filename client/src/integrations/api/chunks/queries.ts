import { queryOptions } from "@tanstack/react-query";

import { downloadDocument, getChunk } from "./requests";

export function chunkQueryOptions(chunkId: string) {
  return queryOptions({
    queryKey: ["chunks", chunkId],
    queryFn: () => getChunk(chunkId),
  });
}

/** The PDF of a document, which never changes. */
export function documentFileQueryOptions(documentId: string) {
  return queryOptions({
    queryKey: ["document-files", documentId],
    queryFn: () => downloadDocument(documentId),
    staleTime: "static",
  });
}
