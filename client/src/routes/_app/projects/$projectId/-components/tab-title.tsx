import { useQuery } from "@tanstack/react-query";

import type { TabContent } from "@/features/workspace/tabs";
import { chatQueryOptions } from "@/integrations/api/chats/queries";
import { documentsQueryOptions } from "@/integrations/api/projects/queries";

interface TabTitleProps {
  projectId: string;
  content: TabContent;
}

/** The name of what a tab shows. */
export function TabTitle({ projectId, content }: TabTitleProps) {
  switch (content.kind) {
    case "chat":
      return <ChatTitle chatId={content.chatId} />;
    case "new-chat":
      return "New chat";
    case "documents":
      return "Documents";
    case "document":
      return (
        <DocumentTitle projectId={projectId} documentId={content.documentId} />
      );
  }
}

function ChatTitle({ chatId }: { chatId: string }) {
  const { data: chat } = useQuery(chatQueryOptions(chatId));

  return chat?.title ?? "Chat";
}

interface DocumentTitleProps {
  projectId: string;
  documentId: string;
}

function DocumentTitle({ projectId, documentId }: DocumentTitleProps) {
  const { data: documents } = useQuery(documentsQueryOptions(projectId));

  return documents?.find(({ id }) => id === documentId)?.file_name ?? "PDF";
}
