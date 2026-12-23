import { expect, test } from "vitest";

import { isDataUrl, isWebUrl } from "@/lib/url";

test("only http and https addresses are web addresses", () => {
  expect(isWebUrl("https://example.com")).toBe(true);
  expect(isWebUrl("http://example.com")).toBe(true);
  expect(isWebUrl("javascript:alert(1)")).toBe(false);
  expect(isWebUrl("/projects")).toBe(false);
});

test("data addresses are recognized regardless of case", () => {
  expect(isDataUrl(" DATA:image/png;base64,AA")).toBe(true);
  expect(isDataUrl("https://example.com/data:")).toBe(false);
});
