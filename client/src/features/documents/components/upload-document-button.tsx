import { useRef, type ChangeEvent } from "react";

import { ListSectionAction } from "@/components/list-section";
import { Spinner } from "@/components/ui/spinner";

interface UploadDocumentButtonProps {
  isUploading: boolean;
  onChoose: (file: File) => void;
}

/** The button of the section with documents, which lets the user choose a PDF. */
export function UploadDocumentButton({
  isUploading,
  onChoose,
}: UploadDocumentButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  const handleChange = ({ target }: ChangeEvent<HTMLInputElement>) => {
    const file = target.files?.[0];

    // Without this, choosing the same file again would not be a change.
    target.value = "";

    if (file) {
      onChoose(file);
    }
  };

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        aria-label="PDF file"
        className="hidden"
        onChange={handleChange}
      />
      <ListSectionAction
        label={isUploading ? "Uploading…" : "Upload PDF"}
        disabled={isUploading}
        onClick={() => inputRef.current?.click()}
      >
        {isUploading ? <Spinner /> : undefined}
      </ListSectionAction>
    </>
  );
}
