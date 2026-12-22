import { Link } from "@tanstack/react-router";
import { LogOutIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import type { User } from "@/features/auth/api";

import { useLogOutMutation } from "../-hooks/use-log-out-mutation";

interface AppHeaderProps {
  user: User;
}

export function AppHeader({ user }: AppHeaderProps) {
  const { mutate, error, isPending } = useLogOutMutation();

  return (
    <header className="flex h-12 shrink-0 items-center gap-3 border-b px-4">
      <Link to="/" className="mr-auto text-sm font-medium">
        serch
      </Link>
      {error && (
        <p role="alert" className="truncate text-sm text-destructive">
          {error.message}
        </p>
      )}
      <span className="truncate text-sm text-muted-foreground">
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
    </header>
  );
}
