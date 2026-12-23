import { Link } from "@tanstack/react-router";

import { EmptyList } from "@/components/empty-list";
import { Item, ItemContent, ItemGroup, ItemTitle } from "@/components/ui/item";
import type { Chat } from "@/features/chats/api";

interface ChatListProps {
  chats: Chat[];
}

export function ChatList({ chats }: ChatListProps) {
  if (chats.length === 0) {
    return (
      <EmptyList
        title="No chats yet"
        description="Create one to get started."
      />
    );
  }

  return (
    <ItemGroup>
      {chats.map((chat) => (
        <div role="listitem" key={chat.id}>
          <Item
            variant="outline"
            render={<Link to="/chats/$chatId" params={{ chatId: chat.id }} />}
          >
            <ItemContent>
              <ItemTitle>{chat.title}</ItemTitle>
            </ItemContent>
          </Item>
        </div>
      ))}
    </ItemGroup>
  );
}
