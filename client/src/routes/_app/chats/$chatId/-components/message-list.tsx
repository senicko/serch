import { EmptyList } from "@/components/empty-list";
import { Markdown } from "@/components/markdown";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import type { Message } from "@/integrations/api/chats/requests";

interface MessageListProps {
  messages: Message[];
}

export function MessageList({ messages }: MessageListProps) {
  if (messages.length === 0) {
    return (
      <EmptyList
        title="No messages yet"
        description="Questions cannot be asked yet."
      />
    );
  }

  return (
    <ol className="flex flex-col gap-4">
      {messages.map((message) => (
        <li key={message.id}>
          <Card>
            <CardHeader>
              <CardDescription>
                {message.role === "user" ? "You" : "Answer"}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {message.role === "user" ? (
                <p className="wrap-break-word whitespace-pre-wrap">
                  {message.content}
                </p>
              ) : (
                <Markdown markdown={message.content} />
              )}
            </CardContent>
          </Card>
        </li>
      ))}
    </ol>
  );
}
