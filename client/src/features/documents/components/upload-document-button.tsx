import { useRef, type ChangeEvent } from "react";
import type { UseMutationResult } from "@tanstack/react-query";
import { UploadIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { FieldError } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";

interface UploadDocumentButtonProps {
  uploadMutation: UseMutationResult<unknown, Error, File>;
  variant: "outline" | "ghost";
}

/** Lets the user choose a PDF and uploads it. */
export function UploadDocumentButton({
  uploadMutation,
  variant,
}: UploadDocumentButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const { mutate, error, isPending } = uploadMutation;

  const handleChange = ({ target }: ChangeEvent<HTMLInputElement>) => {
    const file = target.files?.[0];

    // Without this, choosing the same file again would not be a change.
    target.value = "";

    if (file) {
      mutate(file);
    }
  };

  return (
    <div className="flex flex-col items-start gap-2 in-data-[slot=empty]:items-center">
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
        variant={variant}
        // The icon and the label line up with those of the documents below.
        className="gap-1.5 px-1.75"
        disabled={isPending}
        onClick={() => inputRef.current?.click()}
      >
        {isPending ? <Spinner /> : <UploadIcon />}
        {isPending ? "Uploading…" : "Upload PDF"}
      </Button>
      {error && (
        <FieldError className="px-2 text-xs">{error.message}</FieldError>
      )}
    </div>
  );
}
