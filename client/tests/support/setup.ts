import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

/** Leaves time for loading the code of a page, which is slow the first time. */
const FIND_TIMEOUT_MS = 5000;

configure({ asyncUtilTimeout: FIND_TIMEOUT_MS });

/** Stands in for scrolling, which jsdom does not support. */
window.scrollTo = () => {};

/** Finds nothing, because jsdom has no layout. */
document.elementFromPoint = () => null;

afterEach(cleanup);
