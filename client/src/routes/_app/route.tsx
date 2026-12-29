import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  createFileRoute,
  Navigate,
  Outlet,
  redirect,
} from "@tanstack/react-router";

import { SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { currentUserQueryOptions } from "@/integrations/api/auth/queries";

import { AppSidebar } from "./-components/app-sidebar";
import { TopBarContext } from "./-components/page-header";

export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context: { queryClient } }) => {
    const user = await queryClient.query({
      ...currentUserQueryOptions(),
      staleTime: "static",
    });

    if (!user) {
      throw redirect({ to: "/login" });
    }
  },
  component: AppLayout,
});

function AppLayout() {
  const [topBar, setTopBar] = useState<HTMLElement | null>(null);
  const { data: user } = useQuery(currentUserQueryOptions());

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <SidebarProvider className="**:data-[slot=sidebar-container]:duration-100 **:data-[slot=sidebar-container]:ease-in-out **:data-[slot=sidebar-gap]:duration-100 **:data-[slot=sidebar-gap]:ease-in-out">
      <AppSidebar user={user} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header
          ref={setTopBar}
          className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 bg-secondary px-2"
        >
          <SidebarTrigger className="hover:bg-border" />
        </header>
        <TopBarContext value={topBar}>
          <Outlet />
        </TopBarContext>
      </div>
    </SidebarProvider>
  );
}
