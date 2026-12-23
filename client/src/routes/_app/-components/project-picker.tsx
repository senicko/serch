import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import type { Project } from "@/integrations/api/projects/requests";

import { useCreateChatMutation } from "../-hooks/use-create-chat-mutation";

interface ProjectPickerProps {
  projects: Project[];
}

/** Asks which project a new chat belongs to and creates it there. */
export function ProjectPicker({ projects }: ProjectPickerProps) {
  const {
    mutate,
    error,
    isPending,
    variables: chosenProjectId,
  } = useCreateChatMutation();

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">
        Choose the project to ask about.
      </p>
      {error && <FieldError>{error.message}</FieldError>}
      <ul className="flex flex-col gap-2">
        {projects.map((project) => (
          <li key={project.id}>
            <Button
              variant="outline"
              size="lg"
              className="w-full justify-between"
              disabled={isPending}
              onClick={() => mutate(project.id)}
            >
              <span className="truncate">{project.name}</span>
              {isPending && project.id === chosenProjectId && <Spinner />}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
