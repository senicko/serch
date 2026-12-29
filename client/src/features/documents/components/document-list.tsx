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
  return (
    <ul className="flex flex-col">
      {documents.map((document) => (
        <DocumentItem
          key={document.id}
          document={document}
          onOpen={() => onOpen(document)}
          onDeleted={() => onDeleted(document)}
        />
      ))}
    </ul>
  );
}
