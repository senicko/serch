import { preloadParser } from "react-native-enriched-markdown/lib/module/web/parseMarkdown.js";

/**
 * Loads the parser that the `Markdown` component needs to show anything.
 *
 * @returns A promise that resolves even if loading fails.
 */
export const loadMarkdownParser: () => Promise<void> = preloadParser;
