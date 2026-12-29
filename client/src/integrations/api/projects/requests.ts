import { api } from "@/integrations/api";

export interface Project {
  id: string;
  name: string;
  created_at: string;
}

export type DocumentStatus =
  | "uploading"
  | "queued"
  | "processing"
  | "parsed"
  | "searchable"
  | "complete"
  | "failed";

export interface ProjectDocument {
  id: string;
  project_id: string;
  file_name: string;
  size_bytes: number;
  status: DocumentStatus;
  /** Why the ingestion failed, or null if it did not. */
  error_code: string | null;
  created_at: string;
}

/** Lets the browser send one file straight to the file storage. */
export interface UploadLink {
  url: string;
  /** Headers that the request must have. */
  headers: Record<string, string>;
}

interface DocumentUpload {
  /** The document of this file, which may have been in the project already. */
  document: ProjectDocument;
  /** Where to send the file, or null if it has already arrived. */
  upload: UploadLink | null;
}

interface FileDescription {
  file_name: string;
  size_bytes: number;
  /** SHA-256 hash of the file in lowercase hexadecimal digits. */
  sha256: string;
}

interface ProjectAnswer {
  project: Project;
}

export const MAX_PROJECT_NAME_LENGTH = 200;
export const MAX_DOCUMENT_SIZE_BYTES = 50_000_000;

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

/** Adds a document whose file has not been sent yet. */
export const startDocumentUpload = (projectId: string, file: FileDescription) =>
  api.request<DocumentUpload>("POST", `/projects/${projectId}/documents`, file);

/** Queues a document whose file has been sent. */
export const finishDocumentUpload = (documentId: string) =>
  api
    .request<{
      document: ProjectDocument;
    }>("POST", `/documents/${documentId}/complete`)
    .then((answer) => answer.document);

export const deleteDocument = (documentId: string) =>
  api.request<void>("DELETE", `/documents/${documentId}`);
