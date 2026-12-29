import { useRef, type ChangeEvent } from "react";

import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";

import { useUploadDocumentMutation } from "../hooks/use-upload-document-mutation";

interface UploadDocumentButtonProps {
  projectId: string;
}

/** Lets the user choose a PDF and uploads it to a project. */
export function UploadDocumentButton({ projectId }: UploadDocumentButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const { mutate, error, isPending } = useUploadDocumentMutation(projectId);

  const handleChange = ({ target }: ChangeEvent<HTMLInputElement>) => {
    const file = target.files?.[0];

    // Without this, choosing the same file again would not be a change.
    target.value = "";

    if (file) {
      mutate(file);
    }
  };

  return (
    <div className="flex items-center gap-2">
      {error && <FieldError className="text-xs">{error.message}</FieldError>}
      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        aria-label="PDF file"
        className="hidden"
        onChange={handleChange}
      />
      <Button
        size="sm"
        variant="outline"
        disabled={isPending}
        onClick={() => inputRef.current?.click()}
      >
        {isPending && <Spinner />}
        {isPending ? "Uploading…" : "Upload PDF"}
      </Button>
    </div>
  );
}
