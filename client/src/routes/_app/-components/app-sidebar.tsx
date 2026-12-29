import { useParams } from "@tanstack/react-router";

import { Sidebar, useSidebar } from "@/components/ui/sidebar";
import { ProjectList } from "@/features/projects/components/project-list";
import type { User } from "@/integrations/api/auth/requests";

import { useBeforeNavigation } from "../-hooks/use-before-navigation";
import { AppSidebarHeader } from "./app-sidebar-header";

interface AppSidebarProps {
  user: User;
}

/** The account and the projects of the user. It fills its column, but covers the page on narrow screens. */
export function AppSidebar({ user }: AppSidebarProps) {
  const { projectId } = useParams({ strict: false });
  const { isMobile, setOpenMobile } = useSidebar();

  useBeforeNavigation(() => setOpenMobile(false));

  return (
    <Sidebar collapsible={isMobile ? "offcanvas" : "none"} className="w-full">
      <AppSidebarHeader user={user} />
      <ProjectList openProjectId={projectId} />
    </Sidebar>
  );
}
