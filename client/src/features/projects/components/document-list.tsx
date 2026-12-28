import { EmptyList } from "@/components/empty-list";
import { ItemGroup } from "@/components/ui/item";
import type { ProjectDocument } from "@/integrations/api/projects/requests";

import { DocumentItem } from "./document-item";

interface DocumentListProps {
  documents: ProjectDocument[];
}

export function DocumentList({ documents }: DocumentListProps) {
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
        <DocumentItem key={document.id} document={document} />
      ))}
    </ItemGroup>
  );
}
