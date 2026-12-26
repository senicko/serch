import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";

import { useCreateChatMutation } from "../hooks/use-create-chat-mutation";

interface CreateChatButtonProps {
  projectId: string;
}

export function CreateChatButton({ projectId }: CreateChatButtonProps) {
  const { mutate, error, isPending } = useCreateChatMutation();

  return (
    <div className="flex items-center gap-2">
      {error && (
        <FieldError className="line-clamp-2 text-xs">
          {error.message}
        </FieldError>
      )}
      <Button size="sm" disabled={isPending} onClick={() => mutate(projectId)}>
        {isPending && <Spinner />}
        New chat
      </Button>
    </div>
  );
}
