import { LogOutIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { SidebarFooter } from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import { useLogOutMutation } from "@/features/auth/hooks/use-log-out-mutation";
import type { User } from "@/integrations/api/auth/requests";

interface AppSidebarFooterProps {
  user: User;
}

/** Shows who is logged in and lets them log out. */
export function AppSidebarFooter({ user }: AppSidebarFooterProps) {
  const { mutate, error, isPending } = useLogOutMutation();

  return (
    <SidebarFooter className="border-t">
      {error && (
        <p role="alert" className="px-2 text-xs text-destructive">
          {error.message}
        </p>
      )}
      <div className="flex items-center gap-2 pl-2">
        <span
          className="mr-auto truncate text-sm text-muted-foreground"
          title={user.email}
        >
          {user.email}
        </span>
        <Button
          variant="ghost"
          size="sm"
          disabled={isPending}
          onClick={() => mutate()}
        >
          {isPending ? <Spinner /> : <LogOutIcon />}
          Log out
        </Button>
      </div>
    </SidebarFooter>
  );
}
