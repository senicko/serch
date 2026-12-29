import { createContext } from "react";

/** Opens the place that a citation refers to, given the ID of its chunk. */
export const OpenCitationContext = createContext<(chunkId: string) => void>(
  () => {}
);
