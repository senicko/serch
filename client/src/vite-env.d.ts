interface ImportMetaEnv {
  /** Origin of the serch API, without a trailing slash. */
  readonly VITE_API_URL: string;
}

/** The library does not export this module, so it has no types of its own. */
declare module "react-native-enriched-markdown/lib/module/web/parseMarkdown.js" {
  export function preloadParser(): Promise<void>;
}
