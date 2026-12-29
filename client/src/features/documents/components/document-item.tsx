import { useState } from "react";
import { FileTextIcon, Trash2Icon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import type {
  DocumentStatus,
  ProjectDocument,
} from "@/integrations/api/projects/requests";

import { useDeleteDocumentMutation } from "../hooks/use-delete-document-mutation";

const STATUS_LABELS: Record<Exclude<DocumentStatus, "failed">, string> = {
  uploading: "Upload not finished",
  queued: "Waiting to be read",
  processing: "Reading…",
  searchable: "Searchable",
  complete: "Complete",
};

const FAILURE_MESSAGES: Record<string, string> = {
  "unreadable-document":
    "This PDF is damaged or protected by a password. Upload another copy.",
  "no-text": "This PDF contains only images. Upload a version with text.",
  "parsing-timed-out": "Reading this PDF took too long. Upload a shorter one.",
};

const DEFAULT_FAILURE_MESSAGE =
  "This PDF could not be read. Delete it and upload it again.";

interface DocumentItemProps {
  document: ProjectDocument;
  onOpen: () => void;
  onDeleted: () => void;
}

/** A row for a document in a list, which can be opened and deleted. */
export function DocumentItem({
  document,
  onOpen,
  onDeleted,
}: DocumentItemProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const deleteDocumentMutation = useDeleteDocumentMutation(document, onDeleted);

  return (
    <li className="group/document relative rounded-md px-2 text-sm hover:bg-accent has-focus-visible:bg-accent">
      <div className="flex h-7 items-center gap-1.5">
        <FileTextIcon className="size-3.5 shrink-0 text-muted-foreground" />
        <button
          type="button"
          title={document.file_name}
          // The pseudo-element makes the whole row clickable.
          className="min-w-0 flex-1 truncate text-left outline-none after:absolute after:inset-0 after:rounded-md focus-visible:after:ring-2 focus-visible:after:ring-ring/50 focus-visible:after:ring-inset disabled:text-muted-foreground"
          // The file storage has the file only after the upload.
          disabled={document.status === "uploading"}
          onClick={onOpen}
        >
          {document.file_name}
        </button>
        {/* The button takes the place of the status, except on touch screens, which show both. */}
        <div className="grid shrink-0 items-center justify-items-end *:[grid-area:1/1] pointer-coarse:flex pointer-coarse:gap-1">
          {document.status !== "failed" && (
            <span className="text-xs text-muted-foreground pointer-fine:group-hover/document:opacity-0 pointer-fine:group-has-focus-visible/document:opacity-0">
              {STATUS_LABELS[document.status]}
            </span>
          )}
          <Button
            size="icon-xs"
            variant="ghost"
            className="relative -mr-1.5 opacity-0 group-hover/document:opacity-100 group-has-focus-visible/document:opacity-100 hover:bg-border pointer-coarse:opacity-100"
            aria-label={`Delete the document ${document.file_name}`}
            onClick={() => setIsDeleting(true)}
          >
            <Trash2Icon />
          </Button>
        </div>
      </div>
      {document.status === "failed" && (
        <FieldError className="pr-6 pb-1.5 pl-5 text-xs">
          {FAILURE_MESSAGES[document.error_code ?? ""] ??
            DEFAULT_FAILURE_MESSAGE}
        </FieldError>
      )}
      <DeleteDialog
        title="Delete this document?"
        description="Its file is deleted too. This cannot be undone."
        mutation={deleteDocumentMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </li>
  );
}
