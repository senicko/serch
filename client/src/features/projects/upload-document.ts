import {
  finishDocumentUpload,
  MAX_DOCUMENT_SIZE_BYTES,
  startDocumentUpload,
  type ProjectDocument,
  type UploadLink,
} from "@/integrations/api/projects/requests";

/**
 * Adds a PDF to a project. After a failure, the same call starts the upload again.
 *
 * @throws Error with a message for the user.
 */
export async function uploadDocument(
  projectId: string,
  file: File
): Promise<ProjectDocument> {
  if (file.size === 0) {
    throw new Error("The file is empty. Choose another file.");
  }

  if (file.size > MAX_DOCUMENT_SIZE_BYTES) {
    throw new Error("The file is larger than 50 MB. Choose a smaller file.");
  }

  const { document, upload } = await startDocumentUpload(projectId, {
    file_name: file.name,
    size_bytes: file.size,
    sha256: await computeSha256(file),
  });

  if (!upload) {
    throw new Error(
      `This file is already in the project as ${document.file_name}.`
    );
  }

  await sendFile(upload, file);

  return finishDocumentUpload(document.id);
}

/** Returns the SHA-256 hash of a file in lowercase hexadecimal digits. */
async function computeSha256(file: File) {
  const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());

  return Array.from(new Uint8Array(hash), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("");
}

/** Sends a file to the file storage, without the session cookie. */
async function sendFile({ url, headers }: UploadLink, file: File) {
  const response = await fetch(url, {
    method: "PUT",
    headers,
    body: file,
    credentials: "omit",
  }).catch(() => undefined);

  if (!response?.ok) {
    throw new Error("The file could not be uploaded. Try again.");
  }
}
