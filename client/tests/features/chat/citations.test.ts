import { expect, test } from "vitest";

import { linkCitations } from "@/features/chat/citations";

const FOURTH = "0197b5a0-0000-7000-8000-0000a1b2c3d4-4";
const FORTIETH = "0197b5a0-0000-7000-8000-0000a1b2c3d4-40";

test.each([
  {
    text: "One [a1b2c3d4-40], two[a1b2c3d4-4][a1b2c3d4-40].",
    linked: `One [[1]](citation:${FORTIETH}), two [[2]](citation:${FOURTH}) [[1]](citation:${FORTIETH}).`,
  },
  {
    text: "Both [a1b2c3d4-4, a1b2c3d4-40].",
    linked: `Both [[2]](citation:${FOURTH})[[1]](citation:${FORTIETH}).`,
  },
  { text: "Invented [a1b2c3d4-5].", linked: "Invented." },
  { text: "Still writing [a1b2c3", linked: "Still writing" },
  { text: "Still writing [a1b2c3d4-4, a1b", linked: "Still writing" },
  { text: "A list [1, 2] and [a link](https://example.com)", linked: null },
])("the citations in $text become links", ({ text, linked }) => {
  expect(linkCitations(text, [FORTIETH, FOURTH])).toBe(linked ?? text);
});
