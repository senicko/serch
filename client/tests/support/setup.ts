import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

/** Leaves time for loading the code of a page, which is slow the first time. */
const FIND_TIMEOUT_MS = 5000;

configure({ asyncUtilTimeout: FIND_TIMEOUT_MS });

/** Stands in for scrolling, which jsdom does not support. */
window.scrollTo = () => {};

/** Stands in for watching sizes, which never change because jsdom has no layout. */
window.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

/**
 * Moves the lines between panes out of the way. Without a layout everything is at the same point,
 * and each click would start to resize the panes instead.
 */
const getBoundingClientRect = Element.prototype.getBoundingClientRect;
Element.prototype.getBoundingClientRect = function () {
  return this.matches("[data-slot=resizable-handle]")
    ? new DOMRect(-1000, -1000)
    : getBoundingClientRect.call(this);
};

/** Finds nothing, because jsdom has no layout. */
document.elementFromPoint = () => null;

afterEach(cleanup);
