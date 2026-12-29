import { EmptyList } from "@/components/empty-list";
import { ItemGroup } from "@/components/ui/item";
import type { ProjectDocument } from "@/integrations/api/projects/requests";

import { DocumentItem } from "./document-item";

interface DocumentListProps {
  documents: ProjectDocument[];
  onOpen: (document: ProjectDocument) => void;
  onDeleted: (document: ProjectDocument) => void;
}

export function DocumentList({
  documents,
  onOpen,
  onDeleted,
}: DocumentListProps) {
  if (documents.length === 0) {
    return (
      <EmptyList
        title="No documents yet"
        description="Upload the papers that this project is about."
      />
    );
  }

  return (
    <ItemGroup>
      {documents.map((document) => (
        <DocumentItem
          key={document.id}
          document={document}
          onOpen={() => onOpen(document)}
          onDeleted={() => onDeleted(document)}
        />
      ))}
    </ItemGroup>
  );
}
