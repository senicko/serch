import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { TextFieldForm } from "@/components/text-field-form";
import { MAX_PROJECT_NAME_LENGTH } from "@/features/projects/api";
import { projectsQueryOptions } from "@/features/projects/queries";

import { Page } from "./-components/page";
import { ProjectList } from "./-components/project-list";
import { useCreateProjectMutation } from "./-hooks/use-create-project-mutation";

export const Route = createFileRoute("/_app/")({
  loader: ({ context: { queryClient } }) =>
    queryClient.query(projectsQueryOptions()),
  component: ProjectsPage,
});

function ProjectsPage() {
  const { data: projects } = useSuspenseQuery(projectsQueryOptions());
  const createProjectMutation = useCreateProjectMutation();

  return (
    <Page title="Projects">
      <TextFieldForm
        name="project-name"
        label="New project"
        submitLabel="Create project"
        maxLength={MAX_PROJECT_NAME_LENGTH}
        mutation={createProjectMutation}
      />
      <ProjectList projects={projects} />
    </Page>
  );
}
