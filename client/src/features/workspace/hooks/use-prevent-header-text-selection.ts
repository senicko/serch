import { useEffect } from "react";

/** Keeps a drag that starts in the header of a pane from selecting text. */
export function usePreventHeaderTextSelection() {
  useEffect(() => {
    document.addEventListener("selectstart", preventInHeader);

    return () => document.removeEventListener("selectstart", preventInHeader);
  }, []);
}

// Safari starts a selection even in an element with `user-select: none`, and then extends it over
// the text of every pane that the pointer crosses.
function preventInHeader(event: Event) {
  const node = event.target as Node;
  const element = node instanceof Element ? node : node.parentElement;

  if (element?.closest("[data-tabset-header]")) {
    event.preventDefault();
  }
}
