import { preloadParser } from "react-native-enriched-markdown/lib/module/web/parseMarkdown.js";

/**
 * Loads the parser behind the `Markdown` component, which shows nothing until it is there.
 * Resolves even if loading fails, because the component then tries again.
 */
export const loadMarkdownParser: () => Promise<void> = preloadParser;
