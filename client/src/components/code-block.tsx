import { useEffect, useState } from "react";
import { CheckIcon, CopyIcon } from "lucide-react";
import hljs from "highlight.js/lib/common";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const COPIED_MS = 2000;

interface CodeBlockProps {
  code: string;
  /** The name of the language, empty for plain text. */
  language: string;
  /** Stands above the code instead of the language. */
  title?: string;
  /** Wraps long lines and limits the height, for text of any length such as tool results. */
  isCompact?: boolean;
}

/** A block of code or plain text with a title, a copy button and syntax highlighting. */
export function CodeBlock({
  code,
  language,
  title = language,
  isCompact = false,
}: CodeBlockProps) {
  const [isCopied, setIsCopied] = useState(false);

  useEffect(() => {
    if (!isCopied) {
      return;
    }

    const timeout = setTimeout(() => setIsCopied(false), COPIED_MS);

    return () => clearTimeout(timeout);
  }, [isCopied]);

  const highlighted = hljs.getLanguage(language)
    ? hljs.highlight(code, { language, ignoreIllegals: true }).value
    : undefined;

  const handleCopy = () => {
    navigator.clipboard
      .writeText(code)
      .then(() => setIsCopied(true))
      .catch((error: unknown) => console.error(error));
  };

  return (
    <figure className="overflow-hidden rounded-xl border bg-muted">
      <figcaption className="flex items-center justify-between border-b py-1 pr-1.5 pl-4 text-[11px]/[15px] text-muted-foreground">
        <span>{title}</span>
        <Button
          variant="ghost"
          size="icon-xs"
          aria-label={isCopied ? "Copied" : "Copy code"}
          title={isCopied ? "Copied" : "Copy code"}
          onClick={handleCopy}
        >
          {isCopied ? <CheckIcon /> : <CopyIcon />}
        </Button>
      </figcaption>
      <pre
        className={cn(
          "overflow-x-auto px-4 py-3 font-mono text-xs/[18px]",
          isCompact &&
            "max-h-64 overflow-y-auto wrap-break-word whitespace-pre-wrap"
        )}
      >
        {highlighted === undefined ? (
          <code>{code}</code>
        ) : (
          <code
            className="code-theme"
            dangerouslySetInnerHTML={{ __html: highlighted }}
          />
        )}
      </pre>
    </figure>
  );
}
