import { queryOptions } from "@tanstack/react-query";

import {
  getProject,
  listDocuments,
  listProjects,
  type ProjectDocument,
} from "./requests";

const INGESTION_POLL_INTERVAL_MS = 3000;

/** Whether a worker will soon change the document. */
const isIngestionActive = ({ status }: ProjectDocument) =>
  status === "queued" || status === "processing";

export const projectKeys = {
  list: ["projects", "list"] as const,
  detail: (projectId: string) => ["projects", "detail", projectId] as const,
  documents: (projectId: string) =>
    ["projects", "documents", projectId] as const,
};

export function projectsQueryOptions() {
  return queryOptions({
    queryKey: projectKeys.list,
    queryFn: listProjects,
  });
}

export function projectQueryOptions(projectId: string) {
  return queryOptions({
    queryKey: projectKeys.detail(projectId),
    queryFn: () => getProject(projectId),
  });
}

/** The documents of a project, loaded again every few seconds while one is being read. */
export function documentsQueryOptions(projectId: string) {
  return queryOptions({
    queryKey: projectKeys.documents(projectId),
    queryFn: () => listDocuments(projectId),
    refetchInterval: ({ state }) =>
      state.data?.some(isIngestionActive) && INGESTION_POLL_INTERVAL_MS,
  });
}
