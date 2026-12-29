import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { EmptyList } from "@/components/empty-list";
import { Button } from "@/components/ui/button";
import { NewChat } from "@/features/chat/components/new-chat";
import { CreateProjectDialog } from "@/features/projects/components/create-project-dialog";
import { ProjectSelect } from "@/features/projects/components/project-select";
import { useCollapsedProjectsStore } from "@/features/projects/store/use-collapsed-projects-store";
import type { Chat } from "@/integrations/api/chats/requests";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";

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
  const navigate = Route.useNavigate();
  const expandProject = useCollapsedProjectsStore(
    (state) => state.expandProject
  );

  const selectedProject =
    projects.find(({ id }) => id === projectId) ?? projects.at(0);

  const handleStarted = (chat: Chat) => {
    expandProject(chat.project_id);

    return navigate({ to: "/chats/$chatId", params: { chatId: chat.id } });
  };

  return (
    <>
      <PageHeader title="New chat" />
      {/* The space below is larger, because the exact middle looks too low. */}
      <main className="mx-auto flex min-h-[calc(100svh-(--spacing(12.25)))] w-full max-w-3xl flex-col justify-center px-6 pt-8 pb-[16svh]">
        {selectedProject ? (
          <NewChat
            projectId={selectedProject.id}
            options={
              <ProjectSelect
                projects={projects}
                selectedProject={selectedProject}
                onSelect={(id) =>
                  navigate({ search: { projectId: id }, replace: true })
                }
              />
            }
            onStarted={handleStarted}
          />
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
