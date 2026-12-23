import assert from "node:assert/strict";
import test from "node:test";

import { isDataUrl, isWebUrl } from "../src/lib/url.ts";

test("only http and https addresses are web addresses", () => {
  assert.ok(isWebUrl("https://example.com"));
  assert.ok(isWebUrl("http://example.com"));
  assert.ok(!isWebUrl("javascript:alert(1)"));
  assert.ok(!isWebUrl("/projects"));
});

test("data addresses are recognized regardless of case", () => {
  assert.ok(isDataUrl(" DATA:image/png;base64,AA"));
  assert.ok(!isDataUrl("https://example.com/data:"));
});
