import { queryOptions } from "@tanstack/react-query";

import { getProject, listDocuments, listProjects } from "./requests";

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

export function documentsQueryOptions(projectId: string) {
  return queryOptions({
    queryKey: projectKeys.documents(projectId),
    queryFn: () => listDocuments(projectId),
  });
}
