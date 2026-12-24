import {
  EnrichedMarkdownText,
  type LinkPressEvent,
  type MarkdownImageOccurrence,
  type MarkdownRenderers,
  type MarkdownStyle,
} from "react-native-enriched-markdown";

import { CodeBlock } from "@/components/code-block";
import { isDataUrl, isWebUrl } from "@/lib/url";

const TEXT = {
  fontFamily: "inherit",
  fontSize: 15,
  lineHeight: 23,
  color: "var(--foreground)",
  marginBottom: 14,
};

const HEADING = {
  fontFamily: "inherit",
  fontWeight: "600",
  color: "var(--foreground)",
  marginTop: 8,
  marginBottom: 10,
};

const markdownStyle: MarkdownStyle = {
  paragraph: TEXT,
  h1: { ...HEADING, fontSize: 22, lineHeight: 28 },
  h2: { ...HEADING, fontSize: 19, lineHeight: 26 },
  h3: { ...HEADING, fontSize: 17, lineHeight: 24 },
  h4: { ...HEADING, fontSize: 17, lineHeight: 24 },
  h5: { ...HEADING, fontSize: 17, lineHeight: 24 },
  h6: { ...HEADING, fontSize: 17, lineHeight: 24 },
  list: {
    ...TEXT,
    bulletColor: "var(--muted-foreground)",
    markerColor: "var(--muted-foreground)",
    itemSpacing: 4,
  },
  blockquote: {
    ...TEXT,
    color: "var(--muted-foreground)",
    borderColor: "var(--border)",
    backgroundColor: "transparent",
  },
  codeBlock: { marginBottom: 14 },
  code: {
    fontFamily: "var(--font-mono)",
    fontSize: TEXT.fontSize - 2,
    color: "var(--foreground)",
    backgroundColor: "var(--muted)",
    borderColor: "var(--border)",
  },
  link: { color: "var(--primary)", underline: true },
  strikethrough: { color: "var(--muted-foreground)" },
  thematicBreak: { color: "var(--border)" },
  table: {
    ...TEXT,
    fontSize: 13,
    lineHeight: 18,
    borderColor: "var(--border)",
    headerBackgroundColor: "var(--muted)",
    headerTextColor: "var(--foreground)",
    rowEvenBackgroundColor: "transparent",
    rowOddBackgroundColor: "transparent",
  },
  math: {
    color: "var(--foreground)",
    backgroundColor: "transparent",
    marginBottom: 14,
  },
  inlineMath: { color: "var(--foreground)" },
};

const renderers: MarkdownRenderers = {
  code: (block) => <CodeBlock code={block.code} language={block.language} />,
};

/** Shows images embedded as data URLs and leaves every other image without a source. */
function resolveEmbeddedImageSource({ url }: MarkdownImageOccurrence) {
  return isDataUrl(url) ? undefined : { uri: "" };
}

/** Matches code first, so that a formula is only found outside of it. */
const CODE_OR_FORMULA =
  /(?<code>(`{3,}|~{3,})[\s\S]*?(?:\2|$)|(`+)[\s\S]+?\3)|(?<!\\)(?:\$\$(?<dollars>[\s\S]+?)\$\$|\\\[(?<brackets>[\s\S]+?)\\\]|\\\((?<inline>.+?)\\\))/g;

/**
 * Rewrites formulas to the form that the parser reads correctly, which is dollar signs around a
 * single line. In a formula of several lines, a line with only `=` would make a heading.
 */
function convertFormulas(markdown: string): string {
  return markdown.replace(CODE_OR_FORMULA, (match, ...args) => {
    const { dollars, brackets, inline } = args.at(-1) as Record<
      string,
      string | undefined
    >;
    const block = dollars ?? brackets;

    if (block !== undefined) {
      return `$$${block.trim().replace(/\s*\n\s*/g, " ")}$$`;
    }

    return inline === undefined ? match : `$${inline.trim()}$`;
  });
}

interface MarkdownProps {
  markdown: string;
  /** Receives links that are not web addresses. Web links open in a new tab. */
  onAppLink?: (url: string) => void;
}

/** Renders Markdown, including partial Markdown that is still streaming in. */
export function Markdown({ markdown, onAppLink }: MarkdownProps) {
  const handleLinkPress = ({ url }: LinkPressEvent) => {
    if (!isWebUrl(url)) {
      onAppLink?.(url);
      return;
    }

    window.open(url, "_blank", "noopener,noreferrer");
  };

  return (
    // Restores the list markers that the Tailwind preflight removes.
    <div className="[&_ol]:list-decimal [&_ul]:list-disc [&_ul_ul]:list-[circle]">
      <EnrichedMarkdownText
        markdown={convertFormulas(markdown)}
        markdownStyle={markdownStyle}
        renderers={renderers}
        resolveImageSource={resolveEmbeddedImageSource}
        onLinkPress={handleLinkPress}
        // Without a color the selection highlight is transparent.
        selectionColor="Highlight"
      />
    </div>
  );
}
