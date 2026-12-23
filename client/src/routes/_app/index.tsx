import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { EmptyList } from "@/components/empty-list";
import { Button } from "@/components/ui/button";
import { CreateProjectDialog } from "@/features/projects/components/create-project-dialog";
import { ProjectPicker } from "@/features/projects/components/project-picker";
import { projectsQueryOptions } from "@/integrations/api/projects/queries";

import { Page } from "./-components/page";

export const Route = createFileRoute("/_app/")({
  loader: ({ context: { queryClient } }) =>
    queryClient.query(projectsQueryOptions()),
  component: NewChatPage,
});

function NewChatPage() {
  const { data: projects } = useSuspenseQuery(projectsQueryOptions());

  return (
    <Page title="New chat">
      {projects.length === 0 ? (
        <EmptyList
          title="No projects yet"
          description="A chat belongs to a project. Create one to get started."
          actions={
            <CreateProjectDialog trigger={<Button>New project</Button>} />
          }
        />
      ) : (
        <ProjectPicker projects={projects} />
      )}
    </Page>
  );
}
