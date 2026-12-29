import { useState } from "react";
import { Trash2Icon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemTitle,
} from "@/components/ui/item";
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

/** A document in a list, which can be opened and deleted. */
export function DocumentItem({
  document,
  onOpen,
  onDeleted,
}: DocumentItemProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const deleteDocumentMutation = useDeleteDocumentMutation(document, onDeleted);

  return (
    <Item role="listitem" variant="outline">
      <ItemContent>
        <ItemTitle title={document.file_name}>
          <button
            type="button"
            className="text-left wrap-anywhere underline-offset-4 outline-none focus-visible:underline enabled:hover:underline"
            // The file storage has the file only after the upload.
            disabled={document.status === "uploading"}
            onClick={onOpen}
          >
            {document.file_name}
          </button>
        </ItemTitle>
        {document.status === "failed" ? (
          <FieldError>
            {FAILURE_MESSAGES[document.error_code ?? ""] ??
              DEFAULT_FAILURE_MESSAGE}
          </FieldError>
        ) : (
          <ItemDescription>{STATUS_LABELS[document.status]}</ItemDescription>
        )}
      </ItemContent>
      <ItemActions>
        <Button
          size="icon-sm"
          variant="ghost"
          aria-label={`Delete the document ${document.file_name}`}
          onClick={() => setIsDeleting(true)}
        >
          <Trash2Icon />
        </Button>
      </ItemActions>
      <DeleteDialog
        title="Delete this document?"
        description="Its file is deleted too. This cannot be undone."
        mutation={deleteDocumentMutation}
        isOpen={isDeleting}
        onOpenChange={setIsDeleting}
      />
    </Item>
  );
}
