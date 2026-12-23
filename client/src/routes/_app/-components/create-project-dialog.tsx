import { useState, type ReactElement } from "react";

import { TextFieldForm } from "@/components/text-field-form";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { MAX_PROJECT_NAME_LENGTH } from "@/integrations/api/projects/requests";

import { useCreateProjectMutation } from "../-hooks/use-create-project-mutation";

interface CreateProjectDialogProps {
  /** The button that opens the dialog. */
  trigger: ReactElement;
}

/** A button that opens a dialog for creating a project. */
export function CreateProjectDialog({ trigger }: CreateProjectDialogProps) {
  const [isOpen, setIsOpen] = useState(false);
  const createProjectMutation = useCreateProjectMutation();

  const handleOpenChange = (isNowOpen: boolean) => {
    createProjectMutation.reset();
    setIsOpen(isNowOpen);
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogTrigger render={trigger} />
      <DialogContent>
        <DialogHeader>
          <DialogTitle>New project</DialogTitle>
        </DialogHeader>
        <TextFieldForm
          name="project-name"
          label="Name"
          submitLabel="Create project"
          maxLength={MAX_PROJECT_NAME_LENGTH}
          mutation={createProjectMutation}
          onSaved={() => setIsOpen(false)}
        />
      </DialogContent>
    </Dialog>
  );
}
