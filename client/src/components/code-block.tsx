import { useEffect, useState } from "react";
import { CheckIcon, CopyIcon } from "lucide-react";
import hljs from "highlight.js/lib/common";

import { Button } from "@/components/ui/button";

const COPIED_MS = 2000;

interface CodeBlockProps {
  code: string;
  /** The language of the fence, empty when it has none. */
  language: string;
}

/** A fenced code block with its language, a copy button and syntax highlighting. */
export function CodeBlock({ code, language }: CodeBlockProps) {
  const [isCopied, setIsCopied] = useState(false);

  const highlighted = hljs.getLanguage(language)
    ? hljs.highlight(code, { language, ignoreIllegals: true }).value
    : undefined;

  useEffect(() => {
    if (!isCopied) {
      return;
    }

    const timeout = setTimeout(() => setIsCopied(false), COPIED_MS);

    return () => clearTimeout(timeout);
  }, [isCopied]);

  const handleCopy = () => {
    navigator.clipboard
      .writeText(code)
      .then(() => setIsCopied(true))
      .catch((error: unknown) => console.error(error));
  };

  return (
    <figure className="overflow-hidden rounded-xl border bg-muted">
      <figcaption className="flex items-center justify-between border-b py-1 pr-1.5 pl-4 text-[11px]/[15px] text-muted-foreground">
        <span>{language}</span>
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
      <pre className="overflow-x-auto px-4 py-3 font-mono text-xs/[18px]">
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
