import { TextFieldForm, type TextMutation } from "@/components/text-field-form";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

interface RenameDialogProps {
  title: string;
  label: string;
  currentName: string;
  maxLength: number;
  mutation: TextMutation;
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
}

/** Asks for a new name and saves it. */
export function RenameDialog({
  title,
  label,
  currentName,
  maxLength,
  mutation,
  isOpen,
  onOpenChange,
}: RenameDialogProps) {
  const handleOpenChange = (isNowOpen: boolean) => {
    mutation.reset();
    onOpenChange(isNowOpen);
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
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
          onSaved={() => onOpenChange(false)}
        />
      </DialogContent>
    </Dialog>
  );
}
