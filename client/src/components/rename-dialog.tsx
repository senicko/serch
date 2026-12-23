import { useState } from "react";

import { TextFieldForm, type TextMutation } from "@/components/text-field-form";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

interface RenameDialogProps {
  title: string;
  label: string;
  currentName: string;
  maxLength: number;
  mutation: TextMutation;
}

/** A button that opens a dialog for changing a name. */
export function RenameDialog({
  title,
  label,
  currentName,
  maxLength,
  mutation,
}: RenameDialogProps) {
  const [isOpen, setIsOpen] = useState(false);

  const handleOpenChange = (isNowOpen: boolean) => {
    mutation.reset();
    setIsOpen(isNowOpen);
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogTrigger render={<Button variant="outline" />}>
        Rename
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
        </DialogHeader>
        <TextFieldForm
          name="new-name"
          label={label}
          submitLabel="Save"
          maxLength={maxLength}
          defaultValue={currentName}
          mutation={mutation}
          onSaved={() => setIsOpen(false)}
        />
      </DialogContent>
    </Dialog>
  );
}
