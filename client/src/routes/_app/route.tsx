import { useQuery } from "@tanstack/react-query";
import {
  createFileRoute,
  Navigate,
  Outlet,
  redirect,
} from "@tanstack/react-router";

import { currentUserQueryOptions } from "@/features/auth/queries";

import { AppHeader } from "./-components/app-header";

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
  const { data: user } = useQuery(currentUserQueryOptions());

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="flex min-h-svh flex-col">
      <AppHeader user={user} />
      <Outlet />
    </div>
  );
}
