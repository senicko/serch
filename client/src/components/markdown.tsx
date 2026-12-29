import {
  EnrichedMarkdownText,
  type LinkPressEvent,
  type MarkdownImageOccurrence,
  type MarkdownRenderers,
  type MarkdownStyle,
} from "react-native-enriched-markdown";

import { CodeBlock } from "@/components/code-block";
import { isDataUrl, isWebUrl } from "@/lib/url";

interface TextStyle {
  fontSize: number;
  lineHeight: number;
  color: string;
  /** Space below a paragraph, a list and every other block. */
  marginBottom: number;
}

type FontSize = Pick<TextStyle, "fontSize" | "lineHeight">;

interface HeadingSizes {
  h1: FontSize;
  h2: FontSize;
  /** Also the size of every lower level. */
  h3: FontSize;
}

function createMarkdownStyle(
  textStyle: TextStyle,
  headingSizes: HeadingSizes
): MarkdownStyle {
  const { fontSize, color, marginBottom } = textStyle;
  const text = { ...textStyle, fontFamily: "inherit" };
  const heading = {
    fontFamily: "inherit",
    fontWeight: "600",
    color,
    marginTop: 8,
    marginBottom: 10,
  };
  const lowHeading = { ...heading, ...headingSizes.h3 };

  return {
    paragraph: text,
    h1: { ...heading, ...headingSizes.h1 },
    h2: { ...heading, ...headingSizes.h2 },
    h3: lowHeading,
    h4: lowHeading,
    h5: lowHeading,
    h6: lowHeading,
    list: {
      ...text,
      bulletColor: "var(--muted-foreground)",
      markerColor: "var(--muted-foreground)",
      itemSpacing: 4,
    },
    blockquote: {
      ...text,
      color: "var(--muted-foreground)",
      borderColor: "var(--border)",
      backgroundColor: "transparent",
    },
    codeBlock: { marginBottom },
    code: {
      fontFamily: "var(--font-mono)",
      fontSize: fontSize - 2,
      color,
      backgroundColor: "var(--muted)",
      borderColor: "var(--border)",
    },
    link: { color: "var(--primary)", underline: true },
    strikethrough: { color: "var(--muted-foreground)" },
    thematicBreak: { color: "var(--border)" },
    table: {
      ...text,
      fontSize: 13,
      lineHeight: 18,
      borderColor: "var(--border)",
      headerBackgroundColor: "var(--muted)",
      headerTextColor: color,
      rowEvenBackgroundColor: "transparent",
      rowOddBackgroundColor: "transparent",
    },
    math: { color, backgroundColor: "transparent", marginBottom },
    inlineMath: { color },
  };
}

const DEFAULT_STYLE = createMarkdownStyle(
  {
    fontSize: 15,
    lineHeight: 23,
    color: "var(--foreground)",
    marginBottom: 14,
  },
  {
    h1: { fontSize: 22, lineHeight: 28 },
    h2: { fontSize: 19, lineHeight: 26 },
    h3: { fontSize: 17, lineHeight: 24 },
  }
);

const COMPACT_STYLE = createMarkdownStyle(
  {
    fontSize: 13,
    lineHeight: 20,
    color: "var(--muted-foreground)",
    marginBottom: 10,
  },
  {
    h1: { fontSize: 15, lineHeight: 22 },
    h2: { fontSize: 14, lineHeight: 21 },
    h3: { fontSize: 13, lineHeight: 20 },
  }
);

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

/** Rewrites formulas as dollar signs around a single line, which the parser reads correctly. */
function convertFormulas(markdown: string): string {
  return markdown.replace(CODE_OR_FORMULA, (match, ...args) => {
    const { dollars, brackets, inline } = args.at(-1) as Record<
      string,
      string | undefined
    >;
    const block = dollars ?? brackets;

    if (block !== undefined) {
      // On a line of its own, `=` would turn the line above it into a heading.
      return `$$${block.trim().replace(/\s*\n\s*/g, " ")}$$`;
    }

    return inline === undefined ? match : `$${inline.trim()}$`;
  });
}

interface MarkdownProps {
  markdown: string;
  /** Makes the text smaller and gray, for details that stand next to the main text. */
  isCompact?: boolean;
  /** Receives links that are not web addresses, instead of opening them in a new tab. */
  onAppLink?: (url: string) => void;
}

/** Renders Markdown, including partial Markdown that is still streaming in. */
export function Markdown({
  markdown,
  isCompact = false,
  onAppLink,
}: MarkdownProps) {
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
        markdownStyle={isCompact ? COMPACT_STYLE : DEFAULT_STYLE}
        renderers={renderers}
        resolveImageSource={resolveEmbeddedImageSource}
        onLinkPress={handleLinkPress}
        // Without a color the selection highlight is transparent.
        selectionColor="Highlight"
      />
    </div>
  );
}
