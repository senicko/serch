import { EmptyList } from "@/components/empty-list";
import {
  Item,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
import type { ProjectDocument } from "@/integrations/api/projects/requests";

interface DocumentListProps {
  documents: ProjectDocument[];
}

export function DocumentList({ documents }: DocumentListProps) {
  if (documents.length === 0) {
    return (
      <EmptyList
        title="No documents yet"
        description="Documents cannot be uploaded yet."
      />
    );
  }

  return (
    <ItemGroup>
      {documents.map((document) => (
        <Item role="listitem" variant="outline" key={document.id}>
          <ItemContent>
            <ItemTitle>{document.file_name}</ItemTitle>
            <ItemDescription>{document.status}</ItemDescription>
          </ItemContent>
        </Item>
      ))}
    </ItemGroup>
  );
}
