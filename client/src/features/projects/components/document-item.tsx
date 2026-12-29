import { useState } from "react";
import { Trash2Icon } from "lucide-react";

import { DeleteDialog } from "@/components/delete-dialog";
import { Button } from "@/components/ui/button";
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

const STATUS_LABELS: Record<DocumentStatus, string> = {
  uploading: "Upload not finished",
  queued: "Queued",
  processing: "Processing",
  searchable: "Searchable",
  complete: "Complete",
  failed: "Failed",
};

interface DocumentItemProps {
  document: ProjectDocument;
}

/** A document in a list, with a button for deleting it. */
export function DocumentItem({ document }: DocumentItemProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const deleteDocumentMutation = useDeleteDocumentMutation(document);

  return (
    <Item role="listitem" variant="outline">
      <ItemContent>
        <ItemTitle title={document.file_name}>{document.file_name}</ItemTitle>
        <ItemDescription>{STATUS_LABELS[document.status]}</ItemDescription>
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
