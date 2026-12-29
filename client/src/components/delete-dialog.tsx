import type { UseMutationResult } from "@tanstack/react-query";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { FieldError } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";

interface DeleteDialogProps {
  title: string;
  description: string;
  mutation: UseMutationResult<unknown, Error, void>;
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
}

/** Deletes something once the user has confirmed it. */
export function DeleteDialog({
  title,
  description,
  mutation,
  isOpen,
  onOpenChange,
}: DeleteDialogProps) {
  const { mutate, reset, error, isPending } = mutation;

  const handleOpenChange = (isNowOpen: boolean) => {
    reset();
    onOpenChange(isNowOpen);
  };

  return (
    <AlertDialog open={isOpen} onOpenChange={handleOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
        </AlertDialogHeader>
        {error && <FieldError>{error.message}</FieldError>}
        <AlertDialogFooter className="m-0 border-0 bg-transparent p-0">
          <AlertDialogCancel>Keep</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={isPending}
            onClick={() => mutate()}
          >
            {isPending && <Spinner />}
            Delete
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
