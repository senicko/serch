import { ChevronsUpDownIcon, LogOutIcon } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import { useLogOutMutation } from "@/features/auth/hooks/use-log-out-mutation";
import type { User } from "@/integrations/api/auth/requests";

interface AppSidebarHeaderProps {
  user: User;
}

/** Shows who is logged in, with a menu for logging out. */
export function AppSidebarHeader({ user }: AppSidebarHeaderProps) {
  const { mutate, error, isPending } = useLogOutMutation();

  return (
    <>
      <SidebarHeader className="h-10 shrink-0 justify-center border-b py-0">
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger
                render={<SidebarMenuButton />}
                title={user.email}
              >
                <span className="mr-auto truncate">{user.email}</span>
                {isPending ? (
                  <Spinner />
                ) : (
                  <ChevronsUpDownIcon className="text-muted-foreground" />
                )}
              </DropdownMenuTrigger>
              <DropdownMenuContent className="p-1.5 *:data-[slot=dropdown-menu-item]:px-2.5 *:data-[slot=dropdown-menu-item]:py-1.5">
                <DropdownMenuItem disabled={isPending} onClick={() => mutate()}>
                  <LogOutIcon />
                  Log out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      {error && (
        <p role="alert" className="px-4 pt-2 text-xs text-destructive">
          {error.message}
        </p>
      )}
    </>
  );
}
