import { api } from "@/integrations/api";

export interface Project {
  id: string;
  name: string;
  created_at: string;
}

export type DocumentStatus =
  | "queued"
  | "processing"
  | "searchable"
  | "complete"
  | "failed";

export interface ProjectDocument {
  id: string;
  project_id: string;
  file_name: string;
  size_bytes: number;
  status: DocumentStatus;
  created_at: string;
}

interface ProjectAnswer {
  project: Project;
}

export const MAX_PROJECT_NAME_LENGTH = 200;

/** The projects of the logged-in user, newest first. */
export const listProjects = () =>
  api
    .request<{ projects: Project[] }>("GET", "/projects")
    .then((answer) => answer.projects);

export const getProject = (projectId: string) =>
  api
    .request<ProjectAnswer>("GET", `/projects/${projectId}`)
    .then((answer) => answer.project);

export const createProject = (name: string) =>
  api
    .request<ProjectAnswer>("POST", "/projects", { name })
    .then((answer) => answer.project);

export const renameProject = (projectId: string, name: string) =>
  api
    .request<ProjectAnswer>("PATCH", `/projects/${projectId}`, { name })
    .then((answer) => answer.project);

/**
 * Deletes a project with its chats.
 *
 * @throws ApiError if the project contains documents.
 */
export const deleteProject = (projectId: string) =>
  api.request<void>("DELETE", `/projects/${projectId}`);

/** The documents of a project, newest first. */
export const listDocuments = (projectId: string) =>
  api
    .request<{
      documents: ProjectDocument[];
    }>("GET", `/projects/${projectId}/documents`)
    .then((answer) => answer.documents);
