import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { EmptyList } from "@/components/empty-list";
import { Button } from "@/components/ui/button";
import { PromptForm } from "@/features/chat/components/prompt-form";
import { useStartChatMutation } from "@/features/chat/hooks/use-start-chat-mutation";
import { CreateProjectDialog } from "@/features/projects/components/create-project-dialog";
import { ProjectSelect } from "@/features/projects/components/project-select";
import { useCollapsedProjectsStore } from "@/features/projects/store/use-collapsed-projects-store";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";
import type { Project } from "@/integrations/api/projects/requests";

import { PageHeader } from "./-components/page-header";

interface NewChatSearch {
  /** The project of the new chat. Without it, the newest one is selected. */
  projectId?: string;
}

export const Route = createFileRoute("/_app/")({
  validateSearch: ({ projectId }: Record<string, unknown>): NewChatSearch =>
    typeof projectId === "string" ? { projectId } : {},
  loader: ({ context: { queryClient } }) =>
    queryClient.query(projectsQueryOptions()),
  component: NewChatPage,
});

function NewChatPage() {
  const { projectId } = Route.useSearch();
  const { data: projects } = useSuspenseQuery(projectsQueryOptions());

  const selectedProject =
    projects.find(({ id }) => id === projectId) ?? projects.at(0);

  return (
    <>
      <PageHeader title="New chat" />
      {/* The space below is larger, because the exact middle looks too low. */}
      <main className="mx-auto flex min-h-[calc(100svh-(--spacing(12.25)))] w-full max-w-3xl flex-col justify-center px-6 pt-8 pb-[16svh]">
        {selectedProject ? (
          <NewChat projects={projects} selectedProject={selectedProject} />
        ) : (
          <EmptyList
            title="No projects yet"
            description="A chat belongs to a project. Create one to get started."
            actions={
              <CreateProjectDialog trigger={<Button>New project</Button>} />
            }
          />
        )}
      </main>
    </>
  );
}

interface NewChatProps {
  projects: Project[];
  selectedProject: Project;
}

/** Asks for the first question of a chat and the project that it belongs to. */
function NewChat({ projects, selectedProject }: NewChatProps) {
  const navigate = Route.useNavigate();
  const expandProject = useCollapsedProjectsStore(
    (state) => state.expandProject
  );
  const startChatMutation = useStartChatMutation(selectedProject.id, () =>
    expandProject(selectedProject.id)
  );

  return (
    <div className="flex flex-col gap-6">
      <h2 className="text-center text-2xl font-medium text-balance">
        What do you want to find out?
      </h2>
      <PromptForm
        sendMutation={startChatMutation}
        isLarge
        options={
          <ProjectSelect
            projects={projects}
            selectedProject={selectedProject}
            onSelect={(projectId) =>
              navigate({ search: { projectId }, replace: true })
            }
          />
        }
      />
    </div>
  );
}
